# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

"""WhatsApp webhook controllers for Evolution API integration."""

import json
import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class Webhook(http.Controller):
    """Handle WhatsApp webhook events from Evolution API."""

    def _get_available_users(self):
        """Get available users for notifications."""
        return request.env['discuss.channel'].sudo().search([], limit=1).user_ids

    @http.route('/webhook/test', type="json", auth='public', methods=['POST'])
    def webhook_test(self, **kw):
        """Test webhook endpoint."""
        return {
            'success': True,
            'status': 'OK',
            'code': 200
        }

    @http.route('/webhook/partner', type="json", auth='public', methods=['GET'])
    def webhook_partner(self, **kw):
        """Get webhook partner info."""
        get_param = request.env['ir.config_parameter'].sudo().get_param('webhook.url')
        return {
            'success': True,
            'status': 'OK',
            'webhook': get_param,
            'code': 200
        }

    @http.route('/whatsapp/webhook/', methods=['POST'], type="json", auth="public")
    def webhook_post(self, **kwargs):
        """Handle incoming WhatsApp messages from Evolution API webhook (legacy endpoint)."""
        return self._process_webhook_data()

    @http.route('/whatsapp/webhook/messages-upsert', methods=['POST'], type="json", auth="public")
    def webhook_messages_upsert(self, **kwargs):
        """Handle MESSAGES_UPSERT events from Evolution API."""
        return self._process_webhook_data('MESSAGES_UPSERT')

    @http.route('/whatsapp/webhook/messages-update', methods=['POST'], type="json", auth="public")
    def webhook_messages_update(self, **kwargs):
        """Handle MESSAGES_UPDATE events from Evolution API."""
        return self._process_webhook_data('MESSAGES_UPDATE')

    @http.route('/whatsapp/webhook/connection-update', methods=['POST'], type="json", auth="public")
    def webhook_connection_update(self, **kwargs):
        """Handle CONNECTION_UPDATE events from Evolution API."""
        return self._process_webhook_data('CONNECTION_UPDATE')

    @http.route('/whatsapp/webhook/qrcode-updated', methods=['POST'], type="json", auth="public")
    def webhook_qrcode_updated(self, **kwargs):
        """Handle QRCODE_UPDATED events from Evolution API."""
        return self._process_webhook_data('QRCODE_UPDATED')

    @http.route('/whatsapp/webhook/chats-upsert', methods=['POST'], type="json", auth="public")
    def webhook_chats_upsert(self, **kwargs):
        """Handle CHATS_UPSERT events from Evolution API."""
        return self._process_webhook_data('CHATS_UPSERT')

    @http.route('/whatsapp/webhook/chats-update', methods=['POST'], type="json", auth="public")
    def webhook_chats_update(self, **kwargs):
        """Handle CHATS_UPDATE events from Evolution API."""
        return self._process_webhook_data('CHATS_UPDATE')

    def _process_webhook_data(self, event_type=None):
        """Process webhook data from Evolution API."""
        try:
            data = json.loads(request.httprequest.data)
            _logger.info('Received Evolution API webhook: %s', data)

            if not data:
                return request.make_response(
                    data=json.dumps({'error': 'No Data'}),
                    headers=[('Content-Type', 'application/json')]
                )

            # Evolution API webhook format
            event = event_type or data.get('event')
            instance = data.get('instance')
            data_content = data.get('data', {})

            _logger.info('Evolution API Event: %s, Instance: %s', event, instance)

            # Get Evolution API account
            account = request.env['iap.account'].sudo().search([
                ('provider', '=', 'evolution'),
                ('evolution_instance_id', '=', instance),
                ('state', '=', 'registered')
            ], limit=1)

            if not account:
                _logger.warning('No Evolution API account found for instance: %s', instance)
                return request.make_response(
                    data=json.dumps({'error': 'No Evolution API account configured for this instance'}),
                    headers=[('Content-Type', 'application/json')]
                )

            # Handle different Evolution API events
            if event == 'MESSAGES_UPSERT':
                # New message received
                _logger.info('Processing MESSAGES_UPSERT event with data_content: %s', data_content)

                # Evolution API sends the message directly in data, not in data.messages
                if isinstance(data_content, dict) and 'key' in data_content:
                    # Single message in data
                    _logger.info('Processing single message from data_content')
                    self._process_evolution_message(data_content, account, instance)
                elif isinstance(data_content, list):
                    # Multiple messages in data
                    _logger.info('Processing %d messages from data_content list', len(data_content))
                    for message in data_content:
                        self._process_evolution_message(message, account, instance)
                else:
                    # Try to get messages from data_content.messages (fallback)
                    messages = (data_content.get('messages', [])
                              if isinstance(data_content, dict) else [])
                    _logger.info('Trying fallback: %d messages from data_content.messages', len(messages))
                    for message in messages:
                        self._process_evolution_message(message, account, instance)

            elif event == 'MESSAGES_UPDATE':
                # Message status updated (sent, delivered, read)
                self._process_message_update(data_content, account, instance)

            elif event == 'CONNECTION_UPDATE':
                # Connection status changed
                self._process_connection_update(data_content, account, instance)

            elif event == 'QRCODE_UPDATED':
                # QR code updated (for authentication)
                self._process_qr_update(data_content, account, instance)

            elif event == 'CHATS_UPSERT':
                # New chat created
                self._process_chat_upsert(data_content, account, instance)

            elif event == 'CHATS_UPDATE':
                # Chat updated
                self._process_chat_update(data_content, account, instance)

            return request.make_response(
                data=json.dumps({'success': True}),
                headers=[('Content-Type', 'application/json')]
            )

        except Exception as e:
            _logger.error('Error processing Evolution API webhook: %s', e)
            return request.make_response(
                data=json.dumps({'error': str(e)}),
                headers=[('Content-Type', 'application/json')]
            )

    def _process_evolution_message(self, message, account, instance):
        """Process incoming message from Evolution API."""
        try:
            _logger.info('Processing Evolution API message: %s', message)

            # Extract message data from Evolution API format
            key = message.get('key', {})
            message_content = message.get('message', {})

            # Get sender info
            sender_jid = key.get('remoteJid', '')
            sender_name = message.get('pushName', 'Unknown')
            message_id = key.get('id', '')

            _logger.info('Sender JID: %s, Name: %s, Message ID: %s',
                       sender_jid, sender_name, message_id)

            # Extract message text
            message_text = ''
            message_type = 'text'

            if 'ephemeralMessage' in message_content:
                ephemeral_msg_content = message_content['ephemeralMessage'].get('message', {})
                if 'conversation' in ephemeral_msg_content:
                    message_text = ephemeral_msg_content['conversation']
                    _logger.info('Ephemeral text message: %s', message_text)
                elif 'extendedTextMessage' in ephemeral_msg_content:
                    message_text = ephemeral_msg_content['extendedTextMessage'].get('text', '')
                    _logger.info('Ephemeral extended text message: %s', message_text)
            elif 'conversation' in message_content:
                message_text = message_content['conversation']
                _logger.info('Text message: %s', message_text)
            elif 'extendedTextMessage' in message_content:
                message_text = message_content['extendedTextMessage'].get('text', '')
                _logger.info('Extended text message: %s', message_text)
            elif 'buttonsMessage' in message_content:
                message_type = 'buttons'
                message_text = message_content['buttonsMessage'].get('contentText', '')
                _logger.info('Buttons message: %s', message_text)
            elif 'imageMessage' in message_content:
                message_type = 'image'
                message_text = message_content['imageMessage'].get('caption', '')
                _logger.info('Image message with caption: %s', message_text)
            elif 'videoMessage' in message_content:
                message_type = 'video'
                message_text = message_content['videoMessage'].get('caption', '')
                _logger.info('Video message with caption: %s', message_text)
            elif 'audioMessage' in message_content:
                message_type = 'audio'
                _logger.info('Audio message received')
            elif 'documentMessage' in message_content:
                message_type = 'document'
                message_text = message_content['documentMessage'].get('caption', '')
                _logger.info('Document message with caption: %s', message_text)
            elif 'stickerMessage' in message_content:
                message_type = 'sticker'
                _logger.info('Sticker message received')
            elif 'locationMessage' in message_content:
                message_type = 'location'
                location = message_content['locationMessage']
                message_text = (f"📍 Ubicación: {location.get('degreesLatitude', 'N/A')}, "
                              f"{location.get('degreesLongitude', 'N/A')}")
                _logger.info('Location message: %s', message_text)

            # Skip if no text content for text messages (but allow media, buttons, audio, etc.)
            if not message_text and message_type in ['text', 'buttons']:
                _logger.warning('Skipping message with no text content')
                return

            # For media messages without caption, use a default message
            if not message_text and message_type in ['image', 'video', 'audio', 'document', 'sticker']:
                message_text = f"📎 {message_type.title()} enviado"

            # Format phone number (remove @c.us or @g.us)
            whatsapp_number = (sender_jid.replace('@c.us', '')
                             .replace('@g.us', '')
                             .replace('@s.whatsapp.net', ''))
            _logger.info('Formatted WhatsApp number: %s', whatsapp_number)

            # Create message data in aos_whatsapp format
            message_data = {
                'sender': whatsapp_number,
                'sendername': sender_name,
                'messages': message_text,
                'message_type': message_type,
                'instance_id': instance,
                'uuid': message_id,
                'senderkeyhash': message.get('senderkeyhash', ''),
                'recipientkeyhash': message.get('recipientkeyhash', ''),
            }

            _logger.info('Message data prepared: %s', message_data)

            # Process message using mail.channel
            channel = request.env['discuss.channel'].sudo()._process_incoming_message(
                message_data, [], account)

            if channel:
                _logger.info('Evolution API message processed successfully in channel %s',
                           channel.id)
            else:
                _logger.warning('Failed to process Evolution API message - channel is None')

        except Exception as e:
            _logger.error('Error processing Evolution API message: %s', e, exc_info=True)

    def _process_message_update(self, data, account, instance):
        """Process message status update from Evolution API."""
        try:
            _logger.info('Message status update: %s', data)
            # Update message status in Odoo
        except Exception as e:
            _logger.error('Error processing message update: %s', e)

    def _process_connection_update(self, data, account, instance):
        """Process connection status update from Evolution API."""
        try:
            _logger.info('Connection status update: %s', data)
            # Update connection status in Odoo
        except Exception as e:
            _logger.error('Error processing connection update: %s', e)

    def _process_qr_update(self, data, account, instance):
        """Process QR code update from Evolution API."""
        try:
            _logger.info('QR code update: %s', data)
            # Handle QR code for authentication
        except Exception as e:
            _logger.error('Error processing QR update: %s', e)

    def _process_chat_upsert(self, data, account, instance):
        """Process new chat creation from Evolution API."""
        try:
            _logger.info('Chat upsert: %s', data)
            # Handle new chat creation
        except Exception as e:
            _logger.error('Error processing chat upsert: %s', e)

    def _process_chat_update(self, data, account, instance):
        """Process chat update from Evolution API."""
        try:
            _logger.info('Chat update: %s', data)
            # Handle chat updates
        except Exception as e:
            _logger.error('Error processing chat update: %s', e)