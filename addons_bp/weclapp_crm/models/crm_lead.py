# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import models


class CrmLead(models.Model):
    _name = 'crm.lead'
    _inherit = ['crm.lead', 'weclapp.odoo.mixin']

    def post_create_process(self):
        self._mark_lost_as_lost()

    def _mark_lost_as_lost(self):
        """Mark lost stage opportunities as lost in odoo."""
        lost_records = self.search(
            [
                ('stage_id.is_lost', '=', True),
            ]
        )
        lost_records.action_archive()
        self.env.cr.commit()
