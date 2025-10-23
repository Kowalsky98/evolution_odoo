# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

"""Mail thread extension for WhatsApp functionality."""

import logging

from odoo import api, fields, models, _
from odoo.tools import html2plaintext, plaintext2html

_logger = logging.getLogger(__name__)


class MailTemplate(models.Model):
    """Extend mail template to support WhatsApp templates."""

    _inherit = 'mail.template'

    # WhatsApp template fields
    wa_template = fields.Boolean('WhatsApp Default')
    allowed_user_ids = fields.Many2many(
        comodel_name='res.users',
        string="Users",
        domain=[('share', '=', False)])

    @api.model
    def _find_default_for_template(self, model_name):
        """Find default WhatsApp template for model."""
        model_id = self.env['ir.model'].search([('model', '=', model_name)])
        return self.search([
            ('model_id', '=', model_id.id),
            ('wa_template', '=', True),
            '|',
                ('allowed_user_ids', '=', False),
                ('allowed_user_ids', 'in', self.env.user.ids)
        ], limit=1)


class MailThread(models.AbstractModel):
    """Extend mail thread to support WhatsApp messaging."""

    _inherit = 'mail.thread'

    def _notify_thread(self, message, msg_vals=False, **kwargs):
        """Override notification thread to include WhatsApp."""
        recipients_data = super()._notify_thread(message, msg_vals=msg_vals, **kwargs)
        # WhatsApp notification logic can be added here if needed
        return recipients_data

    def _message_whatsapp(self, body, subtype_id=False, partner_ids=False, number_field=False,
                         sms_numbers=None, sms_pid_to_number=None, **kwargs):
        """Main method to post a WhatsApp message on a record.

        :param body: content of WhatsApp message;
        :param subtype_id: mail.message.subtype used in mail.message associated
          to the WhatsApp notification process;
        :param partner_ids: if set is a record set of partners to notify;
        :param number_field: if set is a name of field to use on current record
          to compute a number to notify;
        :param sms_numbers: additional numbers to notify;
        :param sms_pid_to_number: force a number to notify for a given partner ID;
        """
        self.ensure_one()
        sms_pid_to_number = sms_pid_to_number if sms_pid_to_number is not None else {}

        if number_field or (partner_ids is False and sms_numbers is None):
            info = self._sms_get_recipients_info(force_field=number_field)[self.id]
            info_partner_ids = info['partner'].ids if info['partner'] else False
            info_number = info['sanitized'] if info['sanitized'] else info['number']
            if info_partner_ids and info_number:
                sms_pid_to_number[info_partner_ids[0]] = info_number
            if info_partner_ids:
                partner_ids = info_partner_ids + (partner_ids or [])
            if info_number and not info_partner_ids:
                sms_numbers = [info_number] + (sms_numbers or [])

        if subtype_id is False:
            subtype_id = self.env['ir.model.data'].xmlid_to_res_id('mail.mt_note')

        return self.message_post(
            body=plaintext2html(html2plaintext(body)),
            partner_ids=partner_ids or [],
            message_type='whatsapp',
            subtype_id=subtype_id,
            sms_numbers=sms_numbers,
            sms_pid_to_number=sms_pid_to_number,
            **kwargs
        )

    def _message_whatsapp_with_template(self, template=False, template_xmlid=False,
                                       template_fallback='', partner_ids=False, **kwargs):
        """Shortcut method to perform a _message_whatsapp with a template.

        :param template: a valid mail.template record;
        :param template_xmlid: XML ID of a mail.template (if no template given);
        :param template_fallback: plaintext (jinja-enabled) in case template
          and template xml id are falsy;
        """
        self.ensure_one()
        if not template and template_xmlid:
            template = self.env.ref(template_xmlid, raise_if_not_found=False)
        if template:
            body = template._render_field('body', self.ids, compute_lang=True)[self.id]
        else:
            body = self.env['mail.template']._render_template(template_fallback, self._name, self.ids)[self.id]
        return self._message_whatsapp(body, partner_ids=partner_ids, **kwargs)

    def _whatsapp_get_responsible(self, related_message=None, related_record=None, whatsapp_account=None):
        """Get responsible users for WhatsApp messages."""
        # Default implementation - can be overridden in specific models
        return self.env['res.users']