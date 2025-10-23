# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

"""WhatsApp message integration using Evolution API."""

import base64
import json
import logging
import threading

from odoo import api, fields, models, tools
from odoo.tools.mimetypes import guess_mimetype

_logger = logging.getLogger(__name__)


class MailMessage(models.Model):
    """Extend mail.message to support WhatsApp messaging via Evolution API."""

    _inherit = 'mail.message'

    _ACTIVE_THRESHOLD_DAYS = 15

    # WhatsApp message fields
    message_type = fields.Selection(
        selection_add=[('whatsapp', 'WhatsApp')],
        ondelete={'whatsapp': 'set default'})
    whatsapp_message_type = fields.Selection([
        ('outbound', 'Outbound'),
        ('inbound', 'Inbound')
    ], string="Message Type", default='outbound')
    whatsapp_method = fields.Char('Method', default='sendMessage')
    whatsapp_status = fields.Selection([
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('error', 'Error')
    ], default='pending', string='WhatsApp Status')
    whatsapp_response = fields.Text('Response', readonly=True)
    whatsapp_data = fields.Text('Data', readonly=False)
    whatsapp_chat_id = fields.Char(string='Chat ID')
    whatsapp_numbers = fields.Char()
    whatsapp_message_id = fields.Many2one('mail.message', string="Parent")
    wa_message_ids = fields.One2many(
        'mail.message', 'whatsapp_message_id',
        string='Related WhatsApp Messages')

    # Evolution API integration
    evolution_instance_id = fields.Char('Evolution Instance ID')

    def _send_whatsapp_message_evolution(self, account):
        """Send WhatsApp message using Evolution API."""
        try:
            from ..tools.sms_api_evolution import SmsApiEvolution
            api_client = SmsApiEvolution(self.env, account)

            # Parse WhatsApp data
            if not self.whatsapp_data:
                self.whatsapp_status = 'error'
                self.whatsapp_response = 'No message data'
                return

            try:
                data = json.loads(self.whatsapp_data)
            except json.JSONDecodeError:
                self.whatsapp_status = 'error'
                self.whatsapp_response = 'Invalid JSON data'
                return

            # Prepare message content
            message_content = self.body or ''

            if self.whatsapp_method == 'sendFile' and self.attachment_ids:
                # Handle file attachments
                for attachment in self.attachment_ids:
                    mimetype = guess_mimetype(base64.b64decode(attachment.datas))
                    if mimetype == 'application/octet-stream':
                        mimetype = 'video/mp4'

                    # Format number for WhatsApp
                    phone_number = data.get('phone', '')
                    formatted_number = ''.join(filter(str.isdigit, phone_number))

                    # Send as text message with file info
                    result = api_client._send_sms_batch([{
                        'content': f"📎 {attachment.name}\n{message_content}",
                        'numbers': [{'number': formatted_number, 'uuid': str(self.id)}]
                    }])

                    if result and result[0].get('state') == 'success':
                        self.whatsapp_status = 'sent'
                        self.whatsapp_response = json.dumps(result[0])
                        _logger.info('WhatsApp file message sent successfully: %s', self.id)
                    else:
                        self.whatsapp_status = 'error'
                        self.whatsapp_response = (
                            json.dumps(result[0]) if result else 'No response')
                        _logger.warning('Failed to send WhatsApp file message: %s', self.id)
            else:
                # Format number for WhatsApp
                phone_number = data.get('phone', '')
                formatted_number = ''.join(filter(str.isdigit, phone_number))

                # Send text message
                result = api_client._send_sms_batch([{
                    'content': message_content,
                    'numbers': [{'number': formatted_number, 'uuid': str(self.id)}]
                }])

                if result and result[0].get('state') == 'success':
                    self.whatsapp_status = 'sent'
                    self.whatsapp_response = json.dumps(result[0])
                    _logger.info('WhatsApp message sent successfully: %s', self.id)
                else:
                    self.whatsapp_status = 'error'
                    self.whatsapp_response = (
                        json.dumps(result[0]) if result else 'No response')
                    _logger.warning('Failed to send WhatsApp message: %s', self.id)

        except Exception as e:
            self.whatsapp_status = 'error'
            self.whatsapp_response = str(e)
            _logger.error('Error sending WhatsApp message %s: %s', self.id, e)

    def _split_batch(self):
        """Split messages into batches for processing."""
        batch_size = int(self.env['ir.config_parameter'].sudo().get_param(
            'mail.session.batch.size', 500))
        for sms_batch in tools.split_every(batch_size, self.ids):
            yield sms_batch

    def send_whatsapp_evolution(self, account, unlink_failed=False, unlink_sent=True,
                               auto_commit=False, raise_exception=False):
        """Main API method to send WhatsApp messages via Evolution API."""
        filtered_messages = self.filtered(lambda wlog: wlog.whatsapp_status == 'pending')
        for batch_ids in filtered_messages._split_batch():
            for message in self.browse(batch_ids):
                message._send_whatsapp_message_evolution(account)
            # auto-commit if asked except in testing mode
            if auto_commit and not getattr(threading.current_thread(), 'testing', False):
                self._cr.commit()

    @api.model
    def resend_whatsapp_mail_message(self, ids=None):
        """Send immediately queued messages, committing after each message is sent.

        :param list ids: optional list of emails ids to send. If passed no search
          is performed, and these ids are used instead.
        """
        # Get Evolution API account
        account = self.env['iap.account'].sudo().search([
            ('provider', '=', 'evolution'),
            ('state', '=', 'registered')
        ], limit=1)

        if not account:
            _logger.warning('No Evolution API account configured for WhatsApp')
            return

        domain = [('whatsapp_status', '=', 'pending')]
        filtered_ids = self.search(domain, limit=10000).ids
        if ids:
            ids = list(set(filtered_ids) & set(ids))
        else:
            ids = filtered_ids
        ids.sort()

        result = None
        try:
            # auto-commit except in testing mode
            auto_commit = not getattr(threading.current_thread(), 'testing', False)
            result = self.browse(ids).send_whatsapp_evolution(
                account=account,
                unlink_failed=False,
                unlink_sent=True,
                auto_commit=auto_commit,
                raise_exception=False
            )
        except Exception:
            _logger.exception("Failed processing WhatsApp queue")
        return result

    @api.model
    def create(self, vals):
        """Override create to handle WhatsApp channel responses."""
        message = super().create(vals)

        # Check if this is a message posted in a WhatsApp channel
        if (message.model == 'discuss.channel' and
                message.res_id and
                message.message_type != 'whatsapp' and
                not message.author_id.is_company):  # Not from a bot/system

            channel = self.env['discuss.channel'].browse(message.res_id)
            if channel.channel_type == 'whatsapp' and channel.whatsapp_number:
                _logger.info('Detected response in WhatsApp channel %s, sending to %s',
                           channel.id, channel.whatsapp_number)
                self._send_whatsapp_response(message, channel)

        return message

    def _send_whatsapp_response(self, message, channel):
        """Send response from Discuss to WhatsApp."""
        try:
            # Get Evolution API account
            account = self.env['iap.account'].sudo().search([
                ('provider', '=', 'evolution'),
                ('state', '=', 'registered')
            ], limit=1)

            if not account:
                _logger.warning('No Evolution API account found for sending WhatsApp response')
                return

            from ..tools.sms_api_evolution import SmsApiEvolution
            api_client = SmsApiEvolution(self.env, account)

            # Prepare message content
            from odoo.tools import html2plaintext
            message_text = html2plaintext(message.body or '')

            # Format number for WhatsApp
            formatted_number = ''.join(filter(str.isdigit, channel.whatsapp_number))

            # Check if message has attachments
            if message.attachment_ids:
                # Send media message with attachments
                for attachment in message.attachment_ids:
                    try:
                        # Determine media type based on file extension
                        file_extension = (attachment.name.split('.')[-1].lower()
                                       if '.' in attachment.name else '')

                        if file_extension in ['jpg', 'jpeg', 'png', 'gif', 'webp']:
                            media_type = 'image'
                        elif file_extension in ['mp4', 'avi', 'mov', 'wmv', 'webm']:
                            media_type = 'video'
                        elif file_extension in ['mp3', 'wav', 'ogg', 'm4a', 'aac']:
                            media_type = 'audio'
                        elif file_extension in ['pdf', 'doc', 'docx', 'txt', 'rtf']:
                            media_type = 'document'
                        else:
                            media_type = 'document'

                        # Send media message
                        result = api_client._send_media_message(
                            number=formatted_number,
                            media_type=media_type,
                            media_data=attachment.datas,
                            filename=attachment.name,
                            caption=message_text if message_text.strip() else None
                        )

                        if result and result.get('state') == 'success':
                            _logger.info('WhatsApp media sent successfully: %s',
                                       attachment.name)
                        else:
                            _logger.warning('Failed to send WhatsApp media: %s',
                                          attachment.name)

                    except Exception as e:
                        _logger.error('Error sending WhatsApp media %s: %s',
                                    attachment.name, e)

                # If there's also text content, send it as a separate message
                if message_text.strip():
                    result = api_client._send_sms_batch([{
                        'content': message_text,
                        'numbers': [{'number': formatted_number, 'uuid': str(message.id)}]
                    }])
            else:
                # Send text message only
                if not message_text.strip():
                    _logger.warning('Empty message body, skipping WhatsApp send')
                    return

                result = api_client._send_sms_batch([{
                    'content': message_text,
                    'numbers': [{'number': formatted_number, 'uuid': str(message.id)}]
                }])

            if result and result[0].get('state') == 'success':
                _logger.info('WhatsApp response sent successfully to %s: %s',
                           channel.whatsapp_number, message_text[:50])

                # Mark the original message as sent via WhatsApp
                message.write({
                    'message_type': 'whatsapp',
                    'whatsapp_message_type': 'outbound',
                    'whatsapp_status': 'sent',
                    'whatsapp_method': 'sendMessage',
                    'evolution_instance_id': account.evolution_instance_id,
                })
            else:
                _logger.warning('Failed to send WhatsApp response to %s',
                              channel.whatsapp_number)
                message.write({
                    'whatsapp_status': 'error',
                })

        except Exception as e:
            _logger.error('Error sending WhatsApp response: %s', e)
            message.write({
                'whatsapp_status': 'error',
            })