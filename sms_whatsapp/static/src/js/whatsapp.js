/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component } from "@odoo/owl";

export class WhatsAppButton extends Component {
    static template = "sms_whatsapp.WhatsAppButton";
    static props = ["*"];

    async onClick() {
        // Open WhatsApp compose message wizard
        this.env.services.action.doAction({
            type: 'ir.actions.act_window',
            res_model: 'whatsapp.compose.message',
            view_mode: 'form',
            target: 'new',
            context: {
                default_whatsapp_type: 'post',
                default_model: this.props.model,
                default_res_ids: this.props.resIds,
            }
        });
    }
}

registry.category("view_widgets").add("whatsapp_button", WhatsAppButton);
