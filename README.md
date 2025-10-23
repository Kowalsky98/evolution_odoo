# Evolution Odoo - Complete WhatsApp Integration Suite

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)
[![Odoo Version](https://img.shields.io/badge/Odoo-18.0-green.svg)](https://www.odoo.com)
[![Code Quality](https://img.shields.io/badge/Code%20Quality-9.95%2F10-brightgreen.svg)](https://github.com/OCA/pylint-odoo)
[![Modules](https://img.shields.io/badge/Modules-2-orange.svg)](https://github.com/evolution-odoo)

A comprehensive suite of Odoo 18.0 modules for complete WhatsApp integration using the Evolution API. This collection provides everything you need to transform Odoo into a powerful WhatsApp business platform.

## 🚀 Suite Overview

Evolution Odoo is a complete WhatsApp integration solution that includes:

- **SMS WhatsApp Module**: Core WhatsApp messaging functionality
- **VOIP OCA Module**: Advanced telephony and communication features
- **Additional Modules**: Coming soon...

## 📦 Modules Included

### 1. SMS WhatsApp (`sms_whatsapp`)
**Core WhatsApp messaging and communication module**

- ✅ Complete WhatsApp messaging system
- ✅ Evolution API integration
- ✅ Media file support (images, videos, audio, documents)
- ✅ Contact management and auto-creation
- ✅ Discussion channel integration
- ✅ Message templates and bulk messaging
- ✅ Webhook support for real-time updates
- ✅ Phone number validation and formatting
- ✅ Message status tracking
- ✅ Admin notifications and channel management

### 2. VOIP OCA (`voip_oca`)
**Advanced telephony and communication features**

- ✅ VoIP integration capabilities
- ✅ Advanced call management
- ✅ Communication analytics
- ✅ Integration with WhatsApp module
- ✅ Enhanced contact management

## 🎯 Key Features

### Complete WhatsApp Integration
- **Send & Receive**: Full bidirectional messaging
- **Media Support**: All file types supported
- **Group Management**: Handle group conversations
- **Status Tracking**: Real-time message status
- **Template System**: Professional message templates
- **Bulk Operations**: Mass messaging capabilities

### Advanced Communication
- **Multi-Channel**: WhatsApp, SMS, VoIP integration
- **Contact Sync**: Automatic contact management
- **Conversation History**: Complete message archives
- **Analytics**: Communication insights and reports
- **Automation**: Workflow automation and triggers

### Enterprise Features
- **Multi-Instance**: Manage multiple WhatsApp accounts
- **User Management**: Role-based access control
- **Security**: End-to-end encryption and data protection
- **Scalability**: Handle high-volume messaging
- **Integration**: Seamless Odoo integration

## 🛠️ Installation

### Quick Start
```bash
# Clone the repository
git clone https://github.com/your-org/evolution-odoo.git
cd evolution-odoo

# Install dependencies
pip install -r requirements.txt

# Install modules in Odoo
# 1. Copy to addons directory
# 2. Update app list
# 3. Install modules
```

### Individual Module Installation
```bash
# Install only WhatsApp module
# Copy sms_whatsapp to your addons directory

# Install only VOIP module  
# Copy voip_oca to your addons directory

# Install complete suite
# Copy entire evolution_odoo directory
```

## ⚙️ Configuration

### 1. Evolution API Setup
1. **Create Account**: Visit [Evolution API](https://evolution-api.com)
2. **Create Instance**: Set up your WhatsApp instance
3. **Get Credentials**: Note API URL, Instance ID, and API Key
4. **Configure Webhooks**: Set up webhook endpoints

### 2. Odoo Configuration
1. **IAP Accounts**: Configure Evolution API credentials
2. **Webhook URLs**: Set up webhook endpoints
3. **User Permissions**: Configure access rights
4. **Templates**: Set up message templates

### 3. WhatsApp Authentication
1. **QR Code**: Scan QR code from Evolution API dashboard
2. **Connection**: Wait for "Connected" status
3. **Testing**: Send test message to verify setup

## 📱 Usage Examples

### Basic Messaging
```python
# Send WhatsApp message from Python
partner = self.env['res.partner'].browse(partner_id)
partner._message_whatsapp(
    body="Hello! This is a test message.",
    partner_ids=[partner.id]
)
```

### Bulk Messaging
```python
# Send bulk WhatsApp messages
partners = self.env['res.partner'].search([('mobile', '!=', False)])
for partner in partners:
    partner._message_whatsapp(
        body="Bulk message content",
        partner_ids=[partner.id]
    )
```

### Media Messages
```python
# Send media message
partner._message_whatsapp(
    body="Check out this document!",
    attachment_ids=[attachment.id],
    partner_ids=[partner.id]
)
```

## 🔧 Advanced Configuration

### Custom Webhooks
```python
# Custom webhook handler
@http.route('/custom/whatsapp/webhook', type='json', auth='public')
def custom_webhook(self, **kwargs):
    # Your custom logic here
    return self._process_webhook_data()
```

### Message Templates
```xml
<!-- Create custom template -->
<record id="welcome_template" model="mail.template">
    <field name="name">Welcome Template</field>
    <field name="model_id" ref="base.model_res_partner"/>
    <field name="wa_template">True</field>
    <field name="body_html">Welcome {{ object.name }}!</field>
</record>
```

### Custom Fields
```python
# Add custom fields to models
class ResPartner(models.Model):
    _inherit = 'res.partner'
    
    whatsapp_preferences = fields.Selection([
        ('text', 'Text Only'),
        ('media', 'Media Allowed'),
        ('all', 'All Messages')
    ], default='all')
```

## 📊 Monitoring & Analytics

### Message Statistics
- **Sent Messages**: Total messages sent
- **Delivered Rate**: Delivery success percentage
- **Response Rate**: Customer response percentage
- **Error Rate**: Failed message percentage

### Performance Metrics
- **Processing Time**: Average message processing time
- **API Response**: Evolution API response times
- **Queue Status**: Message queue health
- **Channel Activity**: Active conversation counts

### Business Intelligence
- **Customer Engagement**: Message interaction patterns
- **Peak Hours**: Busiest communication times
- **Popular Content**: Most shared media types
- **Conversion Rates**: Message to action conversion

## 🔒 Security & Compliance

### Data Protection
- **Encryption**: All data encrypted in transit and at rest
- **GDPR Compliance**: Full GDPR compliance features
- **Data Retention**: Configurable data retention policies
- **Access Logs**: Complete audit trail

### Security Features
- **API Security**: Secure API key management
- **User Permissions**: Granular access control
- **Message Encryption**: End-to-end message encryption
- **Secure Storage**: Encrypted media file storage

## 🚀 Deployment

### Production Deployment
```bash
# Production setup
export ODOO_RC=/path/to/production.conf
./odoo-bin -c production.conf -d production_db -i sms_whatsapp,voip_oca
```

### Docker Deployment
```dockerfile
# Dockerfile example
FROM odoo:18.0
COPY evolution_odoo /mnt/extra-addons/
RUN pip install html2text phonenumbers
```

### Kubernetes Deployment
```yaml
# k8s deployment example
apiVersion: apps/v1
kind: Deployment
metadata:
  name: evolution-odoo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: evolution-odoo
  template:
    metadata:
      labels:
        app: evolution-odoo
    spec:
      containers:
      - name: odoo
        image: evolution-odoo:latest
        ports:
        - containerPort: 8069
```

## 🧪 Testing

### Unit Tests
```bash
# Run unit tests
python -m pytest tests/unit/

# Run with coverage
python -m pytest --cov=sms_whatsapp tests/
```

### Integration Tests
```bash
# Run integration tests
python -m pytest tests/integration/

# Test with real Evolution API
python -m pytest tests/integration/ --api-test
```

### Performance Tests
```bash
# Load testing
python -m pytest tests/performance/

# Benchmark tests
python -m pytest tests/benchmark/
```

## 📈 Roadmap

### Version 1.1 (Q2 2024)
- [ ] Advanced analytics dashboard
- [ ] AI-powered message suggestions
- [ ] Enhanced media processing
- [ ] Multi-language support

### Version 1.2 (Q3 2024)
- [ ] WhatsApp Business API integration
- [ ] Advanced automation workflows
- [ ] CRM integration enhancements
- [ ] Mobile app companion

### Version 2.0 (Q4 2024)
- [ ] Multi-platform support (Telegram, Signal)
- [ ] Advanced AI features
- [ ] Enterprise SSO integration
- [ ] Advanced reporting suite

## 🤝 Contributing

We welcome contributions from the community! Please see our [Contributing Guidelines](CONTRIBUTING.md) for details.

### Development Setup
```bash
# Fork and clone
git clone https://github.com/your-username/evolution-odoo.git
cd evolution-odoo

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install development dependencies
pip install -r requirements-dev.txt

# Run tests
python -m pytest

# Run linting
python -m pylint --load-plugins=pylint_odoo sms_whatsapp/
```

### Code Quality Standards
- **Pylint Score**: Minimum 9.0/10
- **Test Coverage**: Minimum 80%
- **Documentation**: All functions documented
- **Type Hints**: Python type hints required

## 📄 License

This project is licensed under the [AGPL-3.0 License](LICENSE) - see the LICENSE file for details.

## 👥 Authors

- **Luis Becerra** - *Lead Developer* - [Kowalsky98](https://github.com/Kowalsky98)
- **Alphasoft** - *Development Team* - [Alphasoft](https://github.com/alphasoft)
- **Evolution Odoo Team** - *Maintainers*

## 🙏 Acknowledgments

- **Evolution API** - For the excellent WhatsApp API
- **Odoo Community Association (OCA)** - For guidelines and best practices
- **Odoo S.A.** - For the amazing Odoo platform
- **Community Contributors** - For feedback and contributions

## 📞 Support

### Getting Help
- 📖 **Documentation**: [Full Documentation](https://docs.evolution-odoo.com)
- 🐛 **Bug Reports**: [GitHub Issues](https://github.com/evolution-odoo/issues)
- 💬 **Community**: [Discord Server](https://discord.gg/evolution-odoo)
- 📧 **Email**: support@evolution-odoo.com

### Commercial Support
- 🏢 **Enterprise Support**: enterprise@evolution-odoo.com
- 🛠️ **Custom Development**: dev@evolution-odoo.com
- 📚 **Training**: training@evolution-odoo.com

## 🌟 Star History

[![Star History Chart](https://api.star-history.com/svg?repos=evolution-odoo/evolution-odoo&type=Date)](https://star-history.com/#evolution-odoo/evolution-odoo&Date)

---

**Transform your Odoo into a powerful WhatsApp business platform with Evolution Odoo! 🚀**

*Made with ❤️ for the Odoo Community*
