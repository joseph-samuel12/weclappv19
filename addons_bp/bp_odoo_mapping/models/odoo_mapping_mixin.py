# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class OdooMappingMixing(models.AbstractModel):
    _name = "odoo.mapping.mixin"
    _description = "Odoo Mapping Mixin"

    def global_post_create_process(self, model_name):
        """Run post create process."""
        if not model_name:
            return
        self._update_create_record_message(model_name)

    def _update_create_record_message(self, model_name):
        """Update date of the message: <ModelName> created."""
        records = self.env[model_name].search([("external_id", "!=", False)])
        for record in records:
            create_date = record.create_date
            message_ids = self.env["mail.message"].search(
                [
                    ("model", "=", model_name),
                    ("res_id", "=", record.id),
                    ("message_type", "=", "notification"),
                    ("subtype_id", "!=", False),
                ]
            )
            if message_ids:
                query = """
                    UPDATE mail_message
                    SET create_date = %s, date = %s
                    WHERE id IN %s
                """
                self.env.cr.execute(
                    query, (create_date, create_date, tuple(message_ids.ids))
                )

    @api.model
    def _get_odoo_id_from_external_id(self, res_model, external_id):
        """Return Odoo id by external id.

        Args:
            res_model (str): model name
            external_id (str): external id to search

        Returns:
            record: record from res_model.
        """
        if not external_id:
            return False
        record = self._get_odoo_record_from_external_id(res_model, external_id)
        return record.id

    @api.model
    def _get_odoo_record_from_external_id(self, res_model, external_id):
        """Return Odoo record by external id.

        Args:
            res_model (str): model name
            external_id (str): external id to search

        Returns:
            record: record from res_model.
        """
        res_found = self.env[res_model].search(
            [("external_id", "=", external_id)], limit=1
        )
        return res_found
