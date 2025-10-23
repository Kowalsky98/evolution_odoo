# -*- coding: utf-8 -*-
# See LICENSE file for full copyright and licensing details.

"""WhatsApp message composer wizard for Evolution API integration."""

import base64
import logging
from datetime import datetime

import html2text
from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.mimetypes import guess_mimetype

_logger = logging.getLogger(__name__)

try:
    import phonenumbers
    _SMS_PHONENUMBERS_LIB_IMPORTED = True
except ImportError:
    _SMS_PHONENUMBERS_LIB_IMPORTED = False
    _logger.info(
        "The `phonenumbers` Python module is not available. "
        "Phone number validation will be skipped. "
        "Try `pip3 install phonenumbers` to install it."
    )


class WhatsappComposeMessage(models.TransientModel):
    """WhatsApp message composer wizard for Evolution API."""

    _name = 'whatsapp.compose.message'
    _description = "WhatsApp Message (Evolution API)"

    @api.model
    def default_get(self, fields_list):
        """Set default values for the wizard."""
        result = super().default_get(fields_list)
        context = self.env.context
        if context.get('active_model'):
            result['model'] = context['active_model']
            if context.get('active_ids') or context.get('active_id'):
                result['res_ids'] = context.get('active_ids') or [context.get('active_id')]
            partners = self.env['res.partner']
            if result['model'] and context['active_model'] and result['model'] == 'res.partner':
                partners = self.env[result['model']].browse(result['res_ids'])
                result['model'] = result['model'] or 'res.partner'
                result['partner_ids'] = [(6, 0, partners.ids)]
            else:
                partners = self.env[result['model']].browse(result['res_ids']).mapped('partner_id')
                result['partner_ids'] = [(6, 0, partners.ids)]
            wa_template_id = self.env['mail.template']._find_default_for_template(result['model'])
            if wa_template_id and not result.get('wa_template_id'):
                result['template_id'] = wa_template_id.id
            elif not wa_template_id and not result.get('wa_template_id'):
                action = self.env.ref('sms_whatsapp.action_whatsapp_template')
                raise UserError(_("No template available for this model"))
        if context.get('active_ids') and len(context['active_ids']) > 1:
            result['batch_mode'] = True
        return result

    @api.model
    def _get_composition_mode_selection(self):
        """Get composition mode selection options."""
        return [('comment', 'Post on a document'),
                ('mass_mail', 'WhatsApp Mass Mailing'),
                ('mass_post', 'Post on Multiple Documents')]

    composition_mode = fields.Selection(
        selection=_get_composition_mode_selection,
        string='Composition mode',
        default='comment')
    composition_batch = fields.Boolean(
        'Batch composition',
        compute='_compute_composition_batch')
    partner_ids = fields.Many2many('res.partner', string='Contacts')
    subject = fields.Char('Subject')
    message = fields.Text(
        'Contents',
        compute='_compute_body',
        readonly=False,
        store=True)
    batch_mode = fields.Boolean("Is Multiple Records")
    res_domain = fields.Text('Active domain')
    res_id = fields.Integer('Record Document ID', required=False)
    res_ids = fields.Char('Document IDs', required=False)
    model = fields.Char('Object')
    attachment_ids = fields.Many2many(
        'ir.attachment',
        'whatsapp_compose_message_ir_attachments_rel',
        'wizard_id',
        'attachment_id',
        string='Attachments',
        compute='_compute_attachment_ids',
        readonly=False,
        store=True)
    location = fields.Boolean('Location')
    partner_address_id = fields.Many2one('res.partner', string='Address')
    lat = fields.Float('Lat')
    long = fields.Float('Long')
    type = fields.Selection(
        [('contact', 'Contacts'), ('group', 'Groups')],
        default='group')
    whatsapp_type = fields.Selection(
        [('post', 'Post'), ('get', 'Get')],
        default='post')
    template_id = fields.Many2one(
        'mail.template',
        'Use template',
        index=True,
        domain="[('model', '=', model), '|', ('user_id','=', False), ('user_id', '=', uid)]"
    )

    @api.depends('res_ids')
    def _compute_composition_batch(self):
        """Compute if composition is in batch mode."""
        for record in self:
            record.composition_batch = bool(record.res_ids and len(record.res_ids) > 1)

    @api.depends('template_id')
    def _compute_body(self):
        """Compute message body from template."""
        for record in self:
            if record.template_id:
                record.message = record.template_id.body_html
            elif not record.message:
                record.message = ''

    @api.depends('template_id')
    def _compute_attachment_ids(self):
        """Compute attachments from template."""
        for record in self:
            if record.template_id:
                record.attachment_ids = record.template_id.attachment_ids
            elif not record.attachment_ids:
                record.attachment_ids = False

    def _get_phone_numbers(self):
        """Get phone numbers from selected partners."""
        phone_numbers = []
        for partner in self.partner_ids:
            if partner.mobile:
                phone_numbers.append(partner.mobile)
            elif partner.phone:
                phone_numbers.append(partner.phone)
        return phone_numbers

    def _validate_phone_number(self, phone_number):
        """Validate phone number format."""
        if not _SMS_PHONENUMBERS_LIB_IMPORTED:
            return phone_number

        try:
            parsed_number = phonenumbers.parse(phone_number, None)
            if phonenumbers.is_valid_number(parsed_number):
                return phonenumbers.format_number(parsed_number, phonenumbers.PhoneNumberFormat.E164)
        except Exception:
            pass
        return phone_number

    def whatsapp_message_post_new(self, account):
        """Create new WhatsApp message."""
        try:
            phone_numbers = self._get_phone_numbers()
            if not phone_numbers:
                raise UserError(_("No phone numbers found for selected contacts"))

            # Get Evolution API account
            if not account:
                account = self.env['iap.account'].sudo().search([
                    ('provider', '=', 'evolution'),
                    ('state', '=', 'registered')
                ], limit=1)

            if not account:
                raise UserError(_("No Evolution API account configured"))

            from ..tools.sms_api_evolution import SmsApiEvolution
            api_client = SmsApiEvolution(self.env, account)

            # Prepare message content
            message_text = html2text.html2text(self.message or '').strip()
            if not message_text:
                raise UserError(_("Message content cannot be empty"))

            # Send messages
            results = []
            for phone_number in phone_numbers:
                validated_number = self._validate_phone_number(phone_number)
                formatted_number = ''.join(filter(str.isdigit, validated_number))

                if self.attachment_ids:
                    # Send media message
                    for attachment in self.attachment_ids:
                        try:
                            # Determine media type
                            file_extension = (attachment.name.split('.')[-1].lower()
                                           if '.' in attachment.name else '')
                            if file_extension in ['jpg', 'jpeg', 'png', 'gif', 'webp']:
                                media_type = 'image'
                            elif file_extension in ['mp4', 'avi', 'mov', 'wmv', 'webm']:
                                media_type = 'video'
                            elif file_extension in ['mp3', 'wav', 'ogg', 'm4a', 'aac']:
                                media_type = 'audio'
                            else:
                                media_type = 'document'

                            result = api_client._send_media_message(
                                number=formatted_number,
                                media_type=media_type,
                                media_data=attachment.datas,
                                filename=attachment.name,
                                caption=message_text if message_text.strip() else None
                            )
                            results.append(result)
                        except Exception as e:
                            _logger.error('Error sending media message: %s', e)
                            results.append({'state': 'error', 'error': str(e)})
                else:
                    # Send text message
                    result = api_client._send_sms_batch([{
                        'content': message_text,
                        'numbers': [{'number': formatted_number, 'uuid': str(self.id)}]
                    }])
                    if result:
                        results.append(result[0])
                    else:
                        results.append({'state': 'error', 'error': 'No response'})

            # Check results
            success_count = sum(1 for r in results if r.get('state') == 'success')
            if success_count == 0:
                raise UserError(_("Failed to send all WhatsApp messages"))
            elif success_count < len(results):
                _logger.warning("Some WhatsApp messages failed to send")

            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Success'),
                    'message': _('WhatsApp messages sent successfully'),
                    'type': 'success',
                }
            }

        except Exception as e:
            _logger.error('Error sending WhatsApp message: %s', e)
            raise UserError(_('WhatsApp Evolution API Error: %s') % str(e)) from e

    def whatsapp_message_post(self):
        """Main method to send WhatsApp messages."""
        # Get Evolution API account
        account = self.env['iap.account'].sudo().search([
            ('provider', '=', 'evolution'),
            ('state', '=', 'registered')
        ], limit=1)

        if not account:
            raise UserError(_("No Evolution API account configured"))

        return self.whatsapp_message_post_new(account)