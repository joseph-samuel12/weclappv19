# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import models


class MailMessage(models.Model):
    _name = 'mail.message'
    _inherit = ['mail.message', 'weclapp.odoo.mixin']

    def post_create_process(self):
        """Set `date` as same value of `create_date` This can not be done in the
        mapping, because we can not assign the same external_key to two fields."""
        sql_query = """
            UPDATE mail_message
            SET date = create_date
            WHERE external_id is not null
        """
        self.env.cr.execute(sql_query)
