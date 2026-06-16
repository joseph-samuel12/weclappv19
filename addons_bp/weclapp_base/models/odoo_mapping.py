# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

import logging
from datetime import datetime

from dateutil.relativedelta import relativedelta
from odoo import fields, models

_logger = logging.getLogger(__name__)


class OdooMappingLine(models.Model):
    _inherit = "odoo.mapping.line"

    hour_ceiling = fields.Boolean(
        "Hour Ceiling", help=" Add one hour to the date time to make it the next day"
    )

    def _format_date_from_json_int(self, date_number):
        """Convert from JSON number to Datetime.

        The input is assumed to be a JSON number (integer) representing
        the number of milliseconds since 1970-01-01T00:00:00Z, and the function
        converts this number to a datetime object.

        Args:
            date_number (int): Serialized as the milliseconds since
            1970-01-01T00:00:00Z (as a JSON number)
            hour_ceiling (bool): Add one hour to the date time to make
            it the next day
        Returns:
            str representation of the datetime object
        """
        self.ensure_one()
        if not date_number:
            return False
        if self.hour_ceiling:
            date_number += 3600000
        seconds = date_number / 1000
        dt = datetime.fromtimestamp(seconds)
        # Sometimes we get an incorrect date like 0021-03-07,
        #  and we convert that to 2021-03-07 because odoo
        #  raises and error if the date is less than 1000-01-01
        if dt.year < 100:
            dt = dt + relativedelta(years=2000)
        return dt.strftime("%Y-%m-%d %H:%M:%S")

    def _get_renamed_headers_df(self, df):
        """Extend processing of normal lines to process dates from JSON number to
        datetime.

        Args:
            df (Pandas data frame): original pandas data frame

        Returns:
            df: processed pandas data frame
        """
        normal_lines_df = super()._get_renamed_headers_df(df)
        date_lines = self.filtered(lambda line: line.field_type in ("date", "datetime"))

        if not date_lines:
            return normal_lines_df

        for line in date_lines:
            field_name = line.field_name
            if field_name in normal_lines_df.columns:
                normal_lines_df[field_name] = normal_lines_df[field_name].apply(
                    lambda value: line._format_date_from_json_int(value)
                )
        return normal_lines_df
