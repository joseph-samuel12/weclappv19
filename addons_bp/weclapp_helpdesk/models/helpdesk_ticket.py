# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

import logging

from odoo import fields, models

_logger = logging.getLogger(__name__)


class HelpdeskTicket(models.Model):
    _name = 'helpdesk.ticket'
    _inherit = ['helpdesk.ticket', 'weclapp.odoo.mixin']

    external_ticket_ref = fields.Char(
        help='Technical field to store the external ticket reference '
        'to be assigned in the post create process.'
    )

    def post_create_process(self):
        """Set `ticket_ref` from external."""
        _logger.info('...... Assigning external ticket reference.')
        query = """
            UPDATE helpdesk_ticket
            SET ticket_ref = external_ticket_ref
            WHERE external_id is not NULL;
        """
        self.env.cr.execute(query)
