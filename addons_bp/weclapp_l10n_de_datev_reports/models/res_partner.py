# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

import logging

from odoo import models

_logger = logging.getLogger(__name__)


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def post_create_process(self):
        super().post_create_process()
        self._assign_datev_fields()

    def _assign_datev_fields(self):
        """Assign datev fields to partners."""
        _logger.info('..... Assigning Datev Fields.')
        query_supplier = r"""
            UPDATE res_partner
            SET l10n_de_datev_identifier = CAST(supplier_number AS INTEGER)
            WHERE supplier_number IS NOT NULL
            AND supplier_number != ''
            AND supplier_number !~ '[^\d]+';
        """
        self.env.cr.execute(query_supplier)

        query_customer = r"""
            UPDATE res_partner
            SET l10n_de_datev_identifier_customer = CAST(customer_number AS INTEGER)
            WHERE customer_number IS NOT NULL
            AND customer_number != ''
            AND customer_number !~ '[^\d]+';;
        """
        self.env.cr.execute(query_customer)

        self.env.cr.commit()
