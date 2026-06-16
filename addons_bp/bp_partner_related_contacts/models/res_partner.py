# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import Command, _, fields, models
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    _inherit = "res.partner"

    contact_ids = fields.Many2many(
        "res.partner",
        relation="res_partner_contact_rel",
        column1="partner_id",
        column2="contact_id",
        string="Related Contacts",
        help="Contacts linked to this Company on Weclapp.",
        search="_search_related_contact_ids",
    )
    related_to_ids = fields.Many2many(
        "res.partner",
        relation="res_partner_contact_rel",
        column1="contact_id",
        column2="partner_id",
        string="Related To",
        help="Persons and Companies where this Contact is related.",
    )

    def _search_related_contact_ids(self, operator, value):
        return [("self.name", operator, value)]

    def action_convert_related_contacts_to_child(self):
        self.ensure_one()
        if self.parent_id:
            raise ValidationError(
                _(
                    "You cannot convert this company to a child contact "
                    "because it has already as parent"
                    f" Company: {self.parent_id.name}"
                )
            )
        return self._convert_related_contact_to_child()

    def _convert_related_contact_to_child(self, parent_id=None, contact_type="other"):
        """Convert a related contact to a child contact.

        `self` is the contact to be converted to child.

        Args:
            parent_id (record): res.partner record of the Parent
            contact_type (str, optional): Contact type: 'other' or 'contact'.
        """
        self.ensure_one()
        if parent_id:
            parent = parent_id or self.related_to_ids
            parent.write(
                {
                    "contact_ids": [Command.unlink(self.id)],
                }
            )
            self.write(
                {
                    "type": contact_type,
                    "parent_id": parent.id,
                }
            )
        else:
            action = self.env["ir.actions.actions"]._for_xml_id(
                "bp_partner_related_contacts.select_parent_wizard_action"
            )
            parent_id = len(self.related_to_ids) == 1 and self.related_to_ids[:1].id
            action["context"] = {
                "default_partner_id": self.id,
                "default_parent_id": parent_id,
                "related_ids": self.related_to_ids.ids,
            }
            return action
