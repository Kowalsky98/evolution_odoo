# -*- coding: utf-8 -*-
# Copyright 2025. (https://github.com/ric98esley)

"""Lightweight client for Evolution API using the same interface as Odoo's SmsApi."""

import base64
import logging
from typing import Dict, List, Optional

import requests

_logger = logging.getLogger(__name__)


class SmsApiEvolution:
    """Lightweight client for Evolution API using the same interface as Odoo's SmsApi.

    This class intentionally does not inherit from Odoo models; it mimics
    `addons/sms/tools/sms_api.SmsApi` so it can be dropped-in where needed.
    """

    def __init__(self, env, account=None):
        """Initialize the Evolution API client."""
        self.env = env
        self.account = account or self.env['iap.account'].get('sms')

    def _send_sms_batch(self, messages: List[Dict], delivery_reports_url: Optional[str] = False):
        """Send SMS using Evolution API.

        Arguments mirror Odoo's SmsApi._send_sms_batch to remain compatible.
        `messages` is a list of dicts:
          - content: str
          - numbers: list[ { 'uuid': str, 'number': str } ]
        Returns a list of results: [{ 'uuid': str, 'state': str, 'credit': int }]
        """
        if not self.env.registry.ready:
            # Align with Odoo's behavior: do not contact external services during installation
            from odoo import exceptions
            raise exceptions.AccessError("Unavailable during module installation.")

        account = self.account.sudo()
        if not account or getattr(account, 'provider', None) != 'evolution':
            # Defensive: Only this client should be used when provider is Evolution
            # Callers should route here conditionally. We log and fail with server_error otherwise.
            _logger.warning("SmsApiEvolution used with non-evolution provider; aborting call.")
            return [
                {"uuid": number.get('uuid'), "state": "server_error"}
                for message in messages for number in message.get('numbers', [])
            ]

        base_url = (account.evolution_api_url or '').rstrip('/')
        instance_id = (account.evolution_instance_id or '').strip()
        api_key = (account.evolution_api_key or '').strip()

        if not base_url or not instance_id or not api_key:
            _logger.error("Evolution credentials are missing on iap.account %s", account.id)
            return [
                {"uuid": number.get('uuid'), "state": "server_error"}
                for message in messages for number in message.get('numbers', [])
            ]

        timeout_seconds = 15
        results: List[Dict] = []

        for message in messages:
            text = message.get('content') or ''
            media = message.get('media')  # Check for media attachments

            for number_info in message.get('numbers', []):
                uuid = number_info.get('uuid')
                number = (number_info.get('number') or '').strip()

                if not number:
                    results.append({'uuid': uuid, 'state': 'wrong_number_format'})
                    continue

                # Format number for WhatsApp (remove + and spaces, keep only digits)
                formatted_number = ''.join(filter(str.isdigit, number))

                # Evolution API expects number in format: countrycode+number (e.g., 584147528036)
                # Ensure the number is properly formatted
                if not formatted_number:
                    _logger.warning("Invalid number format after cleaning: %s", number)
                    results.append({'uuid': uuid, 'state': 'wrong_number_format'})
                    continue

                # Remove any leading zeros that might have been added incorrectly
                if formatted_number.startswith('0'):
                    formatted_number = formatted_number.lstrip('0')
                    if not formatted_number:
                        _logger.warning("Number became empty after removing leading zeros: %s", number)
                        results.append({'uuid': uuid, 'state': 'wrong_number_format'})
                        continue

                # Determine endpoint and payload based on whether we have media
                if media and len(media) > 0:
                    # Send media message
                    url = f"{base_url}/message/sendMedia/{instance_id}"
                    headers = {
                        'Content-Type': 'application/json',
                        'User-Agent': 'odoo/18.0',
                        'apikey': api_key,
                    }

                    # Get the first attachment
                    attachment = media[0]
                    _logger.info('Preparing media attachment: %s (type: %s)',
                               attachment.get('filename', 'unknown'),
                               attachment.get('mimetype', 'unknown'))

                    # Map mimetype to mediaType according to Evolution API docs
                    mimetype = attachment.get('mimetype', 'application/octet-stream')
                    if mimetype.startswith('image/'):
                        media_type = 'image'
                    elif mimetype.startswith('video/'):
                        media_type = 'video'
                    elif mimetype.startswith('audio/'):
                        media_type = 'audio'
                    elif mimetype == 'application/pdf':
                        media_type = 'document'
                    else:
                        media_type = 'document'

                    # Ensure the media data is properly formatted as base64
                    media_data = attachment.get('datas', '')
                    # Evolution API expects pure base64 data (without data: prefix)
                    if media_data and media_data.startswith('data:'):
                        # Remove data: prefix and get only the base64 content
                        media_data = media_data.split(',', 1)[1] if ',' in media_data else media_data
                    elif media_data and not media_data.startswith('data:'):
                        # If it's already base64, use as is
                        pass

                    # Debug logging for media data
                    _logger.info("Media data type: %s", type(media_data))
                    _logger.info("Media data length: %s", len(media_data) if media_data else 0)
                    _logger.info("Media data starts with: %s", media_data[:50] if media_data else "Empty")

                    payload = {
                        'number': formatted_number,
                        'mediatype': media_type,
                        'media': media_data,
                        'fileName': attachment.get('filename', 'attachment'),
                    }

                    # Add text as caption if provided
                    if text:
                        payload['caption'] = text
                        _logger.info('Adding caption to media: %s', text[:50])

                    # Add options for better delivery
                    payload['options'] = {
                        'delay': 0,
                        'presence': 'composing'
                    }

                else:
                    # Send text message
                    url = f"{base_url}/message/sendText/{instance_id}"
                    headers = {
                        'Content-Type': 'application/json',
                        'User-Agent': 'odoo/18.0',
                        'apikey': api_key,
                    }

                    payload = {
                        'number': formatted_number,
                        'text': text,
                    }

                try:
                    if media and len(media) > 0:
                        _logger.info("Sending media via Evolution API to %s: %s",
                                   formatted_number, attachment.get('filename', 'unknown'))
                        _logger.info("Media type: %s, File size: %d bytes",
                                   media_type, len(attachment.get('datas', '')))
                    else:
                        _logger.info("Sending SMS via Evolution API to %s: %s",
                                   formatted_number, text[:50])
                    _logger.info("Evolution API URL: %s", url)
                    _logger.info("Evolution API Payload keys: %s", list(payload.keys()))
                    if 'mediaMessage' in payload:
                        _logger.info("MediaMessage keys: %s",
                                   list(payload.get('mediaMessage', {}).keys()))
                    response = requests.post(url, json=payload, headers=headers, timeout=timeout_seconds)
                    _logger.info("Evolution API Response Status: %s", response.status_code)
                    _logger.info("Evolution API Response Body: %s", response.text)
                except Exception as exc:
                    _logger.exception("Evolution send failed for uuid %s: %s", uuid, exc)
                    results.append({'uuid': uuid, 'state': 'server_error'})
                    continue

                state = self._map_response_to_state(response)
                _logger.info("Evolution API final state for %s: %s", formatted_number, state)
                results.append({'uuid': uuid, 'state': state})

        return results

    def _map_response_to_state(self, response: requests.Response) -> str:
        """Map Evolution HTTP response to IAP-like state strings expected by Odoo.

        success -> 'success'
        4xx with likely number issue -> 'wrong_number_format'
        401/403 -> 'unregistered'
        otherwise -> 'server_error'
        """
        if 200 <= response.status_code < 300:
            return 'success'

        if response.status_code in (401, 403):
            return 'unregistered'

        if response.status_code in (400, 404):
            # Try to refine using payload if available
            try:
                data = response.json()
                message = (data.get('message') or data.get('error') or '').lower()
            except Exception:
                message = ''
            if any(token in message for token in ['invalid', 'number', 'format']):
                return 'wrong_number_format'
            return 'server_error'

        return 'server_error'

    def _send_media_message(self, number, media_type, media_data, filename, caption=None):
        """Send media message via Evolution API."""
        try:
            # Clean base64 data (remove data:mimetype;base64, prefix if present)
            if isinstance(media_data, str):
                if media_data.startswith('data:'):
                    media_data = media_data.split(',')[1]
                media_bytes = base64.b64decode(media_data)
            else:
                media_bytes = media_data

            # Prepare payload for Evolution API
            payload = {
                'number': number,
                'mediaType': media_type,
                'media': {
                    'data': base64.b64encode(media_bytes).decode('utf-8'),
                    'filename': filename
                }
            }

            # Add caption if provided
            if caption:
                payload['caption'] = caption

            # Send request to Evolution API
            url = f"{self.account.evolution_api_url}/message/sendMedia"
            headers = {
                'Content-Type': 'application/json',
                'apikey': self.account.evolution_api_key,
                'instance': self.account.evolution_instance_id
            }

            response = requests.post(url, json=payload, headers=headers, timeout=30)

            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    return {'state': 'success', 'message_id': data.get('key', {}).get('id')}
                return {'state': 'error', 'error': data.get('message', 'Unknown error')}
            return {'state': 'error', 'error': f'HTTP {response.status_code}'}

        except Exception as e:
            _logger.error('Error sending media message: %s', e)
            return {'state': 'error', 'error': str(e)}