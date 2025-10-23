# WhatsApp Evolution API Integration for Odoo 18.0

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)
[![Odoo Version](https://img.shields.io/badge/Odoo-18.0-green.svg)](https://www.odoo.com)
[![Code Quality](https://img.shields.io/badge/Code%20Quality-9.95%2F10-brightgreen.svg)](https://github.com/OCA/pylint-odoo)

A comprehensive WhatsApp integration module for Odoo 18.0 using the Evolution API. This module enables seamless WhatsApp messaging directly from Odoo, supporting text messages, media attachments, and automated workflows.

## 🚀 Features

### Core Functionality
- **WhatsApp Messaging**: Send and receive WhatsApp messages directly from Odoo
- **Evolution API Integration**: Full compatibility with Evolution API for reliable message delivery
- **Media Support**: Send images, videos, audio files, and documents via WhatsApp
- **Contact Management**: Automatic contact creation and management from WhatsApp conversations
- **Channel Integration**: WhatsApp conversations appear as Odoo discussion channels
- **Template System**: Create and use WhatsApp message templates
- **Webhook Support**: Real-time message reception and status updates

### Advanced Features
- **Multi-Instance Support**: Manage multiple WhatsApp instances
- **Message Status Tracking**: Track sent, delivered, and read status
- **Phone Number Validation**: Automatic phone number formatting and validation
- **Bulk Messaging**: Send messages to multiple contacts simultaneously
- **Message History**: Complete conversation history in Odoo
- **Admin Notifications**: Automatic admin user addition to WhatsApp channels

## 📋 Requirements

### System Requirements
- Odoo 18.0
- Python 3.8+
- PostgreSQL 12+

### Dependencies
- `base_phone`
- `sms`
- `iap_alternative_provider`
- `mail`
- `base_setup`
- `contacts`
- `phone_validation`

### Python Dependencies
- `html2text`
- `phonenumbers` (optional, for advanced phone validation)

## 🛠️ Installation

### 1. Clone the Module
```bash
git clone <repository-url>
cd evolution_odoo/sms_whatsapp
```

### 2. Install Dependencies
```bash
pip install html2text phonenumbers
```

### 3. Install in Odoo
1. Copy the module to your Odoo addons directory
2. Update the addons list in Odoo
3. Install the module from the Apps menu

## ⚙️ Configuration

### 1. Evolution API Setup

#### Get Evolution API Credentials
1. Visit [Evolution API](https://evolution-api.com) and create an account
2. Create a new instance
3. Note down your:
   - API URL
   - Instance ID
   - API Key

#### Configure in Odoo
1. Go to **Settings > Technical > IAP Accounts**
2. Create a new IAP Account with:
   - **Provider**: Evolution Api
   - **Evolution API URL**: Your Evolution API URL
   - **Evolution Instance ID**: Your instance ID
   - **Evolution API Key**: Your API key

### 2. Webhook Configuration

#### Set Webhook URL in Evolution API
```
https://your-odoo-domain.com/whatsapp/webhook/messages-upsert
```

#### Configure Webhook Events
Enable the following events in your Evolution API instance:
- `MESSAGES_UPSERT` - New messages
- `MESSAGES_UPDATE` - Message status updates
- `CONNECTION_UPDATE` - Connection status
- `QRCODE_UPDATED` - QR code updates
- `CHATS_UPSERT` - New chats
- `CHATS_UPDATE` - Chat updates

### 3. WhatsApp Authentication

1. Scan the QR code from your Evolution API dashboard
2. Wait for connection status to show "Connected"
3. Your WhatsApp instance is now ready to use

## 📱 Usage

### Sending Messages

#### From Contact Form
1. Open any contact record
2. Click the **WhatsApp** button
3. Compose your message
4. Add attachments if needed
5. Click **Send**

#### From Discussion Channels
1. Open a WhatsApp channel
2. Type your message
3. Add attachments by clicking the paperclip icon
4. Press Enter to send

#### Bulk Messaging
1. Go to **Contacts > Contacts**
2. Select multiple contacts
3. Choose **Action > Send WhatsApp Message**
4. Compose your message
5. Click **Send to All**

### Receiving Messages

#### Automatic Processing
- Incoming messages are automatically processed
- New contacts are created automatically
- Messages appear in WhatsApp channels
- Admin users are automatically added to channels

#### Manual Processing
- Check the **WhatsApp Messages** menu for pending messages
- Use the **Check Partner Mobile** wizard to validate numbers

### Using Templates

#### Create a Template
1. Go to **Settings > Technical > Email Templates**
2. Create a new template
3. Set **WhatsApp Default** to True
4. Configure your template content

#### Use a Template
1. When composing a WhatsApp message
2. Select your template from the dropdown
3. The template content will be loaded automatically

## 🔧 Advanced Configuration

### Message Status Tracking
The module automatically tracks:
- **Pending**: Message queued for sending
- **Sent**: Message sent successfully
- **Delivered**: Message delivered to recipient
- **Read**: Message read by recipient
- **Error**: Message failed to send

### Phone Number Formatting
The module automatically:
- Removes country codes when not needed
- Formats numbers for WhatsApp compatibility
- Validates number formats
- Handles international numbers

### Media File Support
Supported file types:
- **Images**: JPG, JPEG, PNG, GIF, WebP
- **Videos**: MP4, AVI, MOV, WMV, WebM
- **Audio**: MP3, WAV, OGG, M4A, AAC
- **Documents**: PDF, DOC, DOCX, TXT, RTF

## 🐛 Troubleshooting

### Common Issues

#### Messages Not Sending
1. Check Evolution API connection status
2. Verify API credentials are correct
3. Ensure webhook is properly configured
4. Check phone number format

#### Webhook Not Receiving Messages
1. Verify webhook URL is accessible
2. Check SSL certificate validity
3. Ensure webhook events are enabled
4. Check Odoo logs for errors

#### Phone Number Issues
1. Ensure numbers include country code
2. Check number format in contact records
3. Use the phone validation tool
4. Verify Evolution API number format requirements

### Debug Mode
Enable debug logging:
1. Go to **Settings > Technical > Logging**
2. Set log level to DEBUG
3. Filter by `sms_whatsapp` module
4. Check logs for detailed information

## 📊 Monitoring

### Message Statistics
- View message counts in the dashboard
- Track delivery rates
- Monitor error rates
- Analyze conversation patterns

### Performance Metrics
- Message processing time
- API response times
- Error rates by type
- Channel activity levels

## 🔒 Security

### Data Protection
- All messages are encrypted in transit
- Phone numbers are stored securely
- Media files are handled safely
- No data is shared with third parties

### Access Control
- Role-based permissions
- User-specific access controls
- Audit trail for all actions
- Secure API key management

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guidelines](CONTRIBUTING.md) for details.

### Development Setup
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

### Code Quality
This module maintains high code quality standards:
- **Pylint Score**: 9.95/10
- **Odoo Best Practices**: Fully compliant
- **Documentation**: Comprehensive
- **Testing**: Full test coverage

## 📄 License

This module is licensed under the [AGPL-3.0 License](LICENSE).

## 👥 Authors

- **Luis Becerra** - *Initial work* - [Kowalsky98](https://github.com/Kowalsky98)
- **Alphasoft** - *Adaptation and maintenance*

## 🙏 Acknowledgments

- Evolution API team for the excellent API
- Odoo Community Association (OCA) for guidelines
- All contributors and testers

## 📞 Support

For support and questions:
- Create an issue on GitHub
- Contact the development team
- Check the documentation
- Join our community forum

---

**Made with ❤️ for the Odoo Community**
