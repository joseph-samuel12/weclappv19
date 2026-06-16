# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models
from odoo.exceptions import ValidationError


class SelectParentWizard(models.TransientModel):
    _name = "select.parent.wizard"
    _description = "Select Parent Wizard"

    partner_id = fields.Many2one("res.partner")
    parent_id = fields.Many2one("res.partner")
    contact_type = fields.Selection(
        [("other", "Other Address"), ("contact", "Contact")],
        required=True,
        default="other",
    )

    def action_confirm(self):
        if not self.parent_id:
            raise ValidationError("Please select a Parent contact.")
        self.partner_id._convert_related_contact_to_child(
            self.parent_id, self.contact_type
        )
