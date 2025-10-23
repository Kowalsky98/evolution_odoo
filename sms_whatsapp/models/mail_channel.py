# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

"""WhatsApp channel integration using Evolution API."""

import base64
import logging
from datetime import timedelta

from odoo import api, fields, models, tools
from odoo.tools import html2plaintext

_logger = logging.getLogger(__name__)


class MailChannel(models.Model):
    """Extend discuss.channel to support WhatsApp conversations via Evolution API."""

    _inherit = 'discuss.channel'

    channel_type = fields.Selection(
        selection_add=[('whatsapp', 'WhatsApp Conversation')],
        ondelete={'whatsapp': 'cascade'})
    whatsapp_number = fields.Char("Phone Number")
    whatsapp_channel_valid_until = fields.Datetime(
        "WhatsApp Partner Last Message Datetime",
        compute="_compute_whatsapp_channel_valid_until")
    whatsapp_partner_id = fields.Many2one(
        comodel_name='res.partner',
        string="WhatsApp Partner")
    whatsapp_mail_message_id = fields.Many2one(
        comodel_name='mail.message',
        string="Related message",
        index="btree_not_null")
    # Evolution API fields instead of KlikOdoo
    evolution_instance_id = fields.Char('Evolution Instance ID')
    senderkeyhash = fields.Char()
    recipientkeyhash = fields.Char()

    @api.returns('mail.message', lambda value: value.id)
    def message_post(self, *, message_type='whatsapp', **kwargs):
        """Override message_post to send WhatsApp messages via Evolution API."""
        message = super().message_post(message_type=message_type, **kwargs)
        if not self._context.get('from_odoobot') and self._context.get('uid'):
            self.send_whatsapp_message(message, kwargs)
        return message

    @api.depends('message_ids')
    def _compute_whatsapp_channel_valid_until(self):
        """Compute when the WhatsApp channel expires."""
        self.whatsapp_channel_valid_until = False
        wa_channels = self.filtered(lambda c: c.channel_type == 'whatsapp')
        if wa_channels:
            channel_last_msg_ids = {
                r['id']: r['message_id']
                for r in wa_channels._channel_last_whatsapp_partner_id_message_ids()
            }
            mail_message = self.env['mail.message'].with_prefetch(
                list(channel_last_msg_ids.values()))
            for channel in wa_channels:
                last_msg_id = channel_last_msg_ids.get(channel.id, False)
                if not last_msg_id:
                    continue
                channel.whatsapp_channel_valid_until = (
                    mail_message.browse(last_msg_id).create_date +
                    timedelta(hours=24))

    def _channel_last_whatsapp_partner_id_message_ids(self):
        """Return the last message of the whatsapp_partner_id given whatsapp channels."""
        if not self:
            return []
        self.env['mail.message'].flush_model()
        self.env.cr.execute("""
              SELECT res_id AS id, MAX(mm.id) AS message_id
                FROM mail_message AS mm
                JOIN discuss_channel AS dc ON mm.res_id = dc.id
               WHERE mm.model = 'discuss.channel'
                 AND mm.res_id IN %s
                 AND mm.author_id = dc.whatsapp_partner_id
            GROUP BY mm.res_id
            """, [tuple(self.ids)])
        return self.env.cr.dictfetchall()

    def _get_whatsapp_channel(self, whatsapp_number, evolution_instance_id,
                             sender_name=False, create_if_not_found=False,
                             related_message=False):
        """Create or get WhatsApp channel using Evolution API."""
        channel_domain = [
            ('whatsapp_number', '=', whatsapp_number),
            ('evolution_instance_id', '=', evolution_instance_id)
        ]

        channel = self.sudo().search(
            channel_domain, order='create_date desc', limit=1)

        if not channel and create_if_not_found:
            # Create new WhatsApp channel
            channel_name = (f"{whatsapp_number} ({related_message.record_name})"
                           if related_message and related_message.record_name
                           else whatsapp_number)
            channel = self.sudo().with_context(
                tools.clean_context(self.env.context)).create({
                    'name': channel_name,
                    'channel_type': 'whatsapp',
                    'whatsapp_number': whatsapp_number,
                    'whatsapp_partner_id': self.env['res.partner'].
                    _find_or_create_from_number(whatsapp_number, sender_name).id,
                    'evolution_instance_id': evolution_instance_id,
                    'whatsapp_mail_message_id': (
                        related_message.id if related_message else None),
                })

            # Add members to channel
            partners_to_notify = channel.whatsapp_partner_id
            # Add admin user to channel so they can see it in Discuss
            admin_user = self.env['res.users'].sudo().search(
                [('login', '=', 'admin')], limit=1)
            if not admin_user:
                # Fallback to user ID 2
                admin_user = self.env['res.users'].sudo().search(
                    [('id', '=', 2)], limit=1)

            if admin_user:
                all_partners = partners_to_notify | admin_user.partner_id
                channel.channel_member_ids = [
                    (0, 0, {'partner_id': partner.id})
                    for partner in all_partners]
                channel._broadcast(all_partners.ids)
                _logger.info('Added admin user %s to WhatsApp channel %s',
                           admin_user.partner_id.name, channel.id)
            else:
                _logger.warning(
                    'Admin user not found, channel created without admin access')

        return channel

    def send_whatsapp_message(self, message_id, kwargs):
        """Send WhatsApp message using Evolution API."""
        if not self.whatsapp_number:
            return

        try:
            # Get Evolution API account
            account = self.env['iap.account'].sudo().get('sms')
            if not account or account.provider != 'evolution':
                _logger.warning('No Evolution API account configured')
                return

            from ..tools.sms_api_evolution import SmsApiEvolution
            api_client = SmsApiEvolution(self.env, account)

            # Prepare message content
            html_to_plain_text = html2plaintext(kwargs.get('body', ''))

            if kwargs.get('attachment_ids'):
                # Handle attachments (simplified for now)
                for attachment in self.env['ir.attachment'].browse(
                        kwargs.get('attachment_ids')):
                    _logger.info('Attachment sending not fully implemented yet: %s',
                               attachment.name)
            else:
                # Format number for WhatsApp (remove + and spaces, keep only digits)
                formatted_number = ''.join(filter(str.isdigit, self.whatsapp_number))

                # Send text message
                result = api_client._send_sms_batch([{
                    'content': html_to_plain_text,
                    'numbers': [{'number': formatted_number, 'uuid': str(message_id.id)}]
                }])

                if result and result[0].get('state') == 'success':
                    _logger.info('WhatsApp message sent successfully to %s',
                               self.whatsapp_number)
                else:
                    _logger.warning('Failed to send WhatsApp message to %s',
                                  self.whatsapp_number)

        except Exception as e:
            _logger.error('Error sending WhatsApp message: %s', e)

    def _process_incoming_message(self, message_data, attachments=None, account=None):
        """Process incoming WhatsApp message and create/update channel."""
        try:
            whatsapp_number = message_data.get('sender', '')
            sender_name = message_data.get('sendername', '')
            message_text = message_data.get('messages', '')

            if not whatsapp_number or not message_text:
                return False

            # Get Evolution instance ID from account
            evolution_instance_id = account.evolution_instance_id if account else ''

            # Get or create channel
            channel = self._get_whatsapp_channel(
                whatsapp_number=whatsapp_number,
                evolution_instance_id=evolution_instance_id,
                sender_name=sender_name,
                create_if_not_found=True
            )

            if not channel:
                _logger.warning('Failed to create or get WhatsApp channel for %s',
                              whatsapp_number)
                return False

            _logger.info('WhatsApp channel found/created: %s (ID: %s)',
                       channel.name, channel.id)

            # Create message in channel
            message_vals = {
                'body': message_text,
                'message_type': 'whatsapp',
                'author_id': (channel.whatsapp_partner_id.id
                            if channel.whatsapp_partner_id else False),
                'email_from': f"{sender_name or 'Unknown'} <{whatsapp_number}@whatsapp.net>",
                'subtype_id': self.env.ref('mail.mt_note').id,
            }

            message = channel.with_context(from_odoobot=True).message_post(**message_vals)

            # Set WhatsApp specific fields after creation
            message.write({
                'whatsapp_message_type': 'inbound',
                'whatsapp_status': 'sent',  # Mark as sent since it's an incoming message
            })

            # Add ALL admin users to the WhatsApp channel so they can see it in Discuss
            admin_users = self.env['res.users'].sudo().search(
                [('groups_id', 'in', self.env.ref('base.group_system').id)])
            if not admin_users:
                # Fallback: get users with admin login or ID 2
                admin_users = self.env['res.users'].sudo().search(
                    ['|', ('login', '=', 'admin'), ('id', '=', 2)])

            if admin_users and channel.whatsapp_partner_id:
                self._add_admin_users_to_channel(channel, admin_users)

            _logger.info('WhatsApp message created in channel %s: %s',
                       channel.id, message_text)

            # Handle attachments if any
            if attachments:
                self._handle_attachments(message, channel, attachments)

            return channel

        except Exception as e:
            _logger.error('Error processing incoming WhatsApp message: %s', e)
            return False

    def _add_admin_users_to_channel(self, channel, admin_users):
        """Add admin users to the WhatsApp channel."""
        added_users = []
        for admin_user in admin_users:
            # Check if admin is already a member of the channel
            admin_member = channel.channel_member_ids.filtered(
                lambda m: m.partner_id.id == admin_user.partner_id.id)
            if not admin_member:
                # Add admin user to the channel
                channel.channel_member_ids = [
                    (0, 0, {'partner_id': admin_user.partner_id.id})]
                added_users.append(admin_user.partner_id.name)

        if added_users:
            _logger.info('Added admin users to WhatsApp channel %s: %s',
                       channel.id, ', '.join(added_users))
        else:
            _logger.info('All admin users already members of WhatsApp channel %s',
                       channel.id)

    def _handle_attachments(self, message, channel, attachments):
        """Handle message attachments."""
        for filename, data in attachments:
            attachment = self.env['ir.attachment'].create({
                'name': filename,
                'datas': base64.b64encode(data),
                'res_model': 'discuss.channel',
                'res_id': channel.id,
            })
            message.attachment_ids = [(4, attachment.id)]