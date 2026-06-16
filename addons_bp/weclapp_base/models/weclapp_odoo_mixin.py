# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.
from datetime import datetime

from odoo import fields, models


class WeclappOdooMixin(models.AbstractModel):
    _name = "weclapp.odoo.mixin"
    _description = "Weclapp Odoo mixin"

    external_id = fields.Integer(string="External ID", readonly=True)

    def process_date(self, milliseconds):
        """Convert from JSON number to Datetime.

        If the input `milliseconds` is a datetime object,
        it is simply returned.
        Otherwise, the input is assumed to be a JSON number
        (integer) representing
        the number of milliseconds since 1970-01-01T00:00:00Z, and the function
        converts this number to a datetime object.

        Args:
            date (int): Serialized as the milliseconds since
            1970-01-01T00:00:00Z (as a JSON number)
        """
        if not milliseconds:
            return

        if isinstance(milliseconds, datetime):
            return milliseconds

        seconds = milliseconds / 1000
        dt = datetime.fromtimestamp(seconds)
        return dt

    def process_weclapp_id(self, weclapp_id):
        """"""
        if weclapp_id:
            self.external_id = weclapp_id

    def _get_existing_record(self, external_id):
        """Return the existing record in Odoo using weclapp_id field.

        Args:
            weclapp_id (str): Id of the record in Weclapp
        Returns:
            record: Related record in Odoo.
        """
        if not external_id:
            return False
        return self.search([("external_id", "=", external_id)], limit=1)

    def _get_related_record(
        self, model, external_ids, search_field="external_id", limit=1
    ):
        """Get Odoo's related record using `external_id`

        Args:
            model (str): model name, e.g: 'res.partner'
            external_ids (int or list): ids to search the related record.
            search_field (str): field to be used to search.
            Most of the cases `external_id`
            its going to be used, but for some cases,
            like purchase created from offers, the
            field to search can be different.
            limit (int): limit the search. Default to 1.
            Call with limit=None to get all records.

            Call this method giving either one single external_id or a list of
            external_ids.
        """
        if not model or not external_ids:
            return
        ids = external_ids
        if not isinstance(ids, list):
            ids = [external_ids]
        return self.env[model].search([(search_field, "in", ids)], limit=limit)
