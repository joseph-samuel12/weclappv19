# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.
import logging

from odoo import models

_logger = logging.getLogger(__name__)


class ResUsers(models.Model):
    _name = 'res.users'
    _inherit = ['res.users', 'weclapp.odoo.mixin']

    def process_create_operation(self, create_values):
        """Create a new user in Odoo.

        Before creating them, check because some customers have already been
        creating users in Odoo, and this is something we can not control.
        If the users are already created (user email to identify them), we
        just set the `external_id` field.

        Args:
            create_values (list): List of dicts to create the user.
        """
        for value in create_values:
            login = value.get('login')
            found_user = self.with_context(active_test=False).search(
                [('login', '=', login)]
            )
            if found_user:
                found_user.external_id = value.get('external_id')
            else:
                self.create(value)

    def post_create_process(self):
        """Link users with existing Partners."""
        users = self.search(
            [
                ('external_id', '!=', False),
                ('partner_id', '=', False),
            ]
        )
        total = len(users)
        for index, user in enumerate(users, start=1):
            _logger.info(f'..... Linking user to partner {index}/{total}')
            partner = self.env['res.partner'].search(
                [
                    ('email', '=', user.email),
                ],
                limit=1,
            )
            if partner:
                user.partner_id = partner
