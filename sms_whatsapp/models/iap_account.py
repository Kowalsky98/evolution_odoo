# Copyright 2023 ForgeFlow S.L. (https://www.forgeflow.com).
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

"""IAP Account extension for WhatsApp Evolution API integration."""

import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class IapAccount(models.Model):
    """Extend IAP Account to support WhatsApp Evolution API providers."""

    _inherit = "iap.account"

    provider = fields.Selection(
        selection_add=[("whatsapp", "Whatsapp"), ("evolution", "Evolution Api")],
        ondelete={
            "whatsapp": "set default",
            "evolution": "set default",
        },
    )

    # Evolution API fields
    evolution_api_key = fields.Char("Evolution API Key")
    evolution_instance_id = fields.Char("Evolution Instance ID")
    evolution_api_url = fields.Char("Evolution API URL")

    def _get_service_from_provider(self):
        """Return the service name for WhatsApp and Evolution providers."""
        if self.provider in ["whatsapp", "evolution"]:
            # Get or create the 'sms' service
            service = self.env['iap.service'].sudo().search(
                [('technical_name', '=', 'sms')], limit=1)
            if not service:
                _logger.warning("IAP service 'sms' not found. Creating it.")
                service = self.env['iap.service'].sudo().create({
                    'name': 'SMS',
                    'technical_name': 'sms',
                })
            return service
        return super()._get_service_from_provider()

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to mark Evolution accounts as registered."""
        records = super().create(vals_list)
        for record in records:
            if record.provider in ['whatsapp', 'evolution']:
                record.sudo().write({'state': 'registered'})
        return records

    def write(self, vals):
        """Override write to mark Evolution accounts as registered."""
        res = super().write(vals)
        for record in self:
            if (record.provider in ['whatsapp', 'evolution'] and
                    record.state != 'registered'):
                record.sudo().write({'state': 'registered'})
        return res