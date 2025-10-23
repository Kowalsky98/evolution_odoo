# -*- coding: utf-8 -*-
"""Check partner mobile numbers using Evolution API."""

import json
import logging
import re
import time

import requests

from odoo import api, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class CheckPartnerMobile(models.TransientModel):
    """Check partner mobile numbers using Evolution API."""

    _name = "check.partner.mobile"
    _description = "Check Partner Mobile (Evolution API)"

    def check_whatsapps(self):
        """Check WhatsApp numbers using Evolution API."""
        context = dict(self._context or {})
        partners = self.env['res.partner'].browse(context.get('active_ids'))
        partner_to_check = self.env['res.partner']

        for partner in partners:
            if not partner.chat_id:
                partner_to_check += partner

        if not partner_to_check:
            raise UserError(_('There is no partner unchecked WhatsApp mobile.'))

        # Check numbers using Evolution API
        partner_to_check.check_number_whatsapp_evolution()
        return {'type': 'ir.actions.act_window_close'}