# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

"""Partner extension for WhatsApp functionality."""

import logging

from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class ResPartner(models.Model):
    """Inherit Partner for WhatsApp functionality."""

    _inherit = "res.partner"

    # WhatsApp fields
    whatsapp = fields.Char('WhatsApp', default='0')
    whatsapp_type = fields.Selection([
        ('@c.us', 'Contact'),
        ('@g.us', 'Group')
    ], string='WhatsApp Type')
    chat_id = fields.Char(string='Chat ID')
    whatsapp_verified = fields.Boolean('WhatsApp Verified', default=False)

    @api.onchange('mobile')
    def _onchange_mobile(self):
        """Auto-fill WhatsApp number when mobile changes."""
        if not self.mobile:
            return
        mobile_validate = (self._phone_format(fname='mobile', force_format='INTERNATIONAL')
                         or self.mobile)
        # Remove + and spaces, but keep only the number part
        whatsapp_number = mobile_validate.replace('+', '').replace(' ', '').replace('-', '')

        # Get country code to remove it from the number
        if self.country_id and self.country_id.phone_code:
            country_code = str(self.country_id.phone_code)
        elif self.company_id.country_id and self.company_id.country_id.phone_code:
            country_code = str(self.company_id.country_id.phone_code)
        else:
            # Default to Venezuela (58) if no country code found
            country_code = '58'

        # Remove country code if present
        if whatsapp_number.startswith(country_code):
            whatsapp_number = whatsapp_number[len(country_code):]

        # Remove leading zeros
        whatsapp_number = whatsapp_number.lstrip('0')

        # Only set whatsapp if we have a valid number
        if whatsapp_number and whatsapp_number.isdigit():
            self.whatsapp = whatsapp_number
        else:
            self.whatsapp = '0'

    def send_whatsapp(self):
        """Open WhatsApp message composer."""
        return {
            'name': _('WhatsApp Message'),
            'type': 'ir.actions.act_window',
            'res_model': 'whatsapp.compose.message',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_user_id': self.id,
                'default_model': 'res.partner',
                'default_res_id': self.id,
            }
        }

    def _formatting_mobile_number(self):
        """Format mobile number for WhatsApp."""
        for rec in self:
            _logger.info('Formatting mobile number for partner %s: whatsapp=%s, mobile=%s',
                       rec.id, rec.whatsapp, rec.mobile)

            # If whatsapp field is empty or '0', try to use mobile field
            if not rec.whatsapp or rec.whatsapp == '0':
                if rec.mobile:
                    # Use mobile field to generate whatsapp number
                    mobile_validate = (rec._phone_format(fname='mobile', force_format='INTERNATIONAL')
                                     or rec.mobile)
                    whatsapp_number = mobile_validate.replace('+', '').replace(' ', '').replace('-', '')

                    # Get country code to remove it from the number
                    if rec.country_id and rec.country_id.phone_code:
                        country_code = str(rec.country_id.phone_code)
                    elif self.company_id.country_id and self.company_id.country_id.phone_code:
                        country_code = str(self.company_id.country_id.phone_code)
                    else:
                        # Default to Venezuela (58) if no country code found
                        country_code = '58'

                    # Remove country code if present
                    if whatsapp_number.startswith(country_code):
                        whatsapp_number = whatsapp_number[len(country_code):]

                    # Remove leading zeros
                    whatsapp_number = whatsapp_number.lstrip('0')

                    if whatsapp_number and whatsapp_number.isdigit():
                        return country_code + whatsapp_number

                _logger.warning('No valid WhatsApp number found for partner %s', rec.id)
                return ''

            # Get country code
            if rec.country_id and rec.country_id.phone_code:
                country_code = str(rec.country_id.phone_code)
            elif self.company_id.country_id and self.company_id.country_id.phone_code:
                country_code = str(self.company_id.country_id.phone_code)
            else:
                # Default to Venezuela (58) if no country code found
                country_code = '58'
                _logger.warning('No country code found for partner %s, using default Venezuela (58)',
                              rec.id)
            whatsapp_number = rec.whatsapp.strip()

            # Remove + and spaces first
            whatsapp_number = whatsapp_number.replace('+', '').replace(' ', '').replace('-', '')

            # Check if the number already starts with country code
            _logger.info('Debug: country_code=%s, whatsapp_number=%s, starts_with=%s',
                       country_code, whatsapp_number, whatsapp_number.startswith(country_code))

            if whatsapp_number.startswith(country_code):
                # Number already has country code, return as is
                result = whatsapp_number
                _logger.info('Debug: Number has country code, result=%s', result)
            else:
                # Number doesn't have country code, add it
                # Remove leading zeros first
                whatsapp_number = whatsapp_number.lstrip('0')
                if whatsapp_number and whatsapp_number.isdigit():
                    result = country_code + whatsapp_number
                    _logger.info('Debug: Number without country code, result=%s', result)
                else:
                    _logger.warning('Invalid WhatsApp number format for partner %s: %s',
                                  rec.id, rec.whatsapp)
                    return ''

            # Final validation
            if not result or not result.isdigit():
                _logger.warning('Invalid formatted number for partner %s: %s', rec.id, result)
                return ''

            _logger.info('Formatted number for partner %s: %s', rec.id, result)
            return result

    def check_whatsapp_number(self):
        """Check if WhatsApp number is valid using Evolution API."""
        self.ensure_one()

        if not self.whatsapp:
            raise UserError(_('No WhatsApp number found for this contact.'))

        # Get Evolution API account
        account = self.env['iap.account'].sudo().search([
            ('provider', '=', 'evolution'),
            ('state', '=', 'registered')
        ], limit=1)

        if not account:
            raise UserError(_('No Evolution API account configured.'))

        try:
            from ..tools.sms_api_evolution import SmsApiEvolution
            api_client = SmsApiEvolution(self.env, account)

            # Simple validation - just check if we can send a test message
            result = api_client._send_sms_batch([{
                'content': 'Test message',
                'numbers': [{'number': self._formatting_mobile_number(), 'uuid': 'test'}]
            }])

            if result and result[0].get('state') == 'success':
                self.whatsapp_verified = True
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Success'),
                        'message': _('WhatsApp number is valid and active.'),
                        'type': 'success',
                    }
                }

            self.whatsapp_verified = False
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Warning'),
                    'message': _('WhatsApp number is not valid or not active.'),
                    'type': 'warning',
                }
            }
        except Exception as e:
            _logger.error('Error checking WhatsApp number: %s', e)
            raise UserError(_('Error checking WhatsApp number: %s') % str(e)) from e

    @api.model
    def _find_or_create_from_number(self, whatsapp_number, sender_name=None):
        """Find or create partner from WhatsApp number."""
        # Clean the WhatsApp number to ensure exact match
        clean_number = ''.join(filter(str.isdigit, whatsapp_number))
        _logger.info('Looking for WhatsApp partner with number: %s, sender: %s',
                   clean_number, sender_name)

        # Look for existing partner with this EXACT WhatsApp number
        partner = self.search([('whatsapp', '=', clean_number)], limit=1)

        if not partner:
            # Create new partner with WhatsApp-specific name
            partner_name = sender_name or f'WhatsApp {clean_number}'
            partner = self.create({
                'name': partner_name,
                'whatsapp': clean_number,
                'is_company': False,
            })
            _logger.info('Created new WhatsApp partner: %s (%s) - ID: %s',
                       partner_name, clean_number, partner.id)
        else:
            # Update existing partner name if we have a better sender name
            if (sender_name and sender_name != partner.name and
                    not partner.name.startswith('WhatsApp')):
                old_name = partner.name
                partner.write({'name': sender_name})
                _logger.info('Updated WhatsApp partner name: %s -> %s (ID: %s)',
                           old_name, sender_name, partner.id)
            else:
                _logger.info('Found existing WhatsApp partner: %s (%s) - ID: %s',
                           partner.name, clean_number, partner.id)

        return partner