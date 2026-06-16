# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import Command, models


class HelpdeskStage(models.Model):
    _name = 'helpdesk.stage'
    _inherit = ['helpdesk.stage', 'weclapp.odoo.mixin']

    def post_create_process(self):
        """Set Teams from Weclapp to the migrated Stages."""
        stages = self.search([('external_id', '!=', False)])
        teams = self.env['helpdesk.team'].search([('external_id', '!=', False)])
        if stages and teams:
            stages.write({'team_ids': [Command.set(teams.ids)]})
