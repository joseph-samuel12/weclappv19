# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

import json
import logging
import re

import pandas as pd
from odoo import Command, _, api, fields, models, tools
from odoo.exceptions import ValidationError
from odoo.tools.safe_eval import test_python_expr

_logger = logging.getLogger(__name__)

DEFAULT_PYTHON_CODE = """# Execute custom python code.
# Consider the following points:

# - Do not change the function name/params. Implement your
# logic inside the `main` function.

# - Inside the function, you have access to the environment and you can use it
#   like: env['res.partner'].browse(1)

# - You have access to the self.env.context, using the param `ctx`.
# You can use it like:
#   ctx.get('my_key')

# - The parameter `data` is a dictionary containing all
# the data coming from source.
#   Use it depending on your specific case.

# - The parameter `tools` is a dictionary that contains some useful python
#   libraries like: time, datetime, dateutil, re, and print.
#   You can use them inside the function like:
#   tools['time'], tools['datetime'], tools['dateutil'] and
#   tools['print']('....printing inside function')

# - The function must return something. And this value will be used as the
#   result of mapping the line where the function is defined.

def main(env, ctx, data, tools):
    return True
"""


class OdooMapping(models.Model):
    _name = "odoo.mapping"
    _inherit = ["odoo.mapping.mixin"]
    _description = "Odoo Mapping"
    _order = "sequence asc"

    sequence = fields.Integer(default=10)
    name = fields.Char()
    model_id = fields.Many2one("ir.model", required=True, ondelete="cascade")
    line_ids = fields.One2many("odoo.mapping.line", "odoo_mapping_id")
    raw_data = fields.Text(
        string="Sample Raw Data",
        help="Use it as sample to detect automatically the fields "
        "of the source model.",
    )
    batch_ids = fields.One2many("odoo.mapping.batch", "odoo_mapping_id")
    batch_count = fields.Integer(
        compute="_compute_batch_count",
        string="Batches",
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("in_progress", "In Progress"),
            ("done", "Done"),
            ("failed", "Failed"),
        ],
        compute="_compute_state",
        store=True,
    )
    mapping_type = fields.Selection(
        [("mapping", "Mapping"), ("related_mapping", "Related")],
        default="mapping",
        help="Select the type of mapping to use.\n"
        "- Mapping: Use this option to map fields from the source model to "
        "the destination model. This mapping will contain mapping batches.\n"
        "- Related: Use this option to map fields from the source model to "
        "another mapping. This is useful for One2many and Many2many relations."
        "This mapping will not contain mapping batches.",
    )
    skip_post_create_process = fields.Boolean(
        help='Skip the post-create process for this mapping.'
    )

    @api.depends("batch_ids.state")
    def _compute_state(self):
        for rec in self:
            if not rec.batch_ids:
                state = "draft"
            else:
                state = (
                    "done"
                    if all(batch.state == "done" for batch in rec.batch_ids)
                    else "failed"
                    if any(batch.state == "failed" for batch in rec.batch_ids)
                    else "in_progress"
                    if any(batch.state == "done" for batch in rec.batch_ids)
                    else "draft"
                )
            rec.state = state

    def _compute_batch_count(self):
        for rec in self:
            rec.batch_count = len(
                rec.batch_ids.filtered(
                    lambda batch: batch.company_id == self.env.company
                )
            )

    @api.onchange("model_id")
    def populate_mapping_lines(self):
        """Get all the fields of source model and put it in the mapping fields."""
        for rec in self:
            rec.line_ids.unlink()
            rec.line_ids = [
                (
                    Command.create(
                        {
                            "field_id": field.id,
                            "odoo_mapping_id": rec.model_id,
                            "sync_field": False,
                        }
                    )
                )
                for field in self.env["ir.model.fields"].search(
                    [("model_id", "=", rec.model_id.id)]
                )
            ]

    def process_all_mapping_batches(self):
        for rec in self:
            # update context to add `migration` key
            rec = rec.with_context(migration=True, no_reset_password=True)
            rec.batch_ids.process_all_operations()
            if not rec.skip_post_create_process:
                rec.run_post_create_process()

    def run_post_create_process(self):
        for rec in self:
            _logger.info("..... Preparing post-create process.")
            ir_models = rec.batch_ids.mapped("model_id")
            for ir_model in ir_models:
                model_name = ir_model.model
                model = self.env[model_name]
                # execute global post create process
                # TODO: document this global_post_create vs post_create_process
                rec.global_post_create_process(model_name)
                # execute specific post create process
                method = "post_create_process"
                if hasattr(model, method):
                    _logger.info("..... Running post create" + f" process for {model}")
                    getattr(model, method)()
                    _logger.info("..... Post create process Done.")

    def process_incoming_raw_data(self, raw_data_list):
        """Process raw data from external source and create mapping batches.

        Args:
            raw_data_list (JSON): list of raw data from external.
        """
        mapped_raw_data = self.get_mapped_raw_data(raw_data_list)
        self.create_mapping_batches(mapped_raw_data)

    def get_mapped_raw_data(self, raw_data_list):
        """Process incoming JSON raw data list.

        Processed raw data is the result of transforming the raw data
        using Odoo mappings and it contains the data ready to be used
        in the Odoo records creation.

        Call this function from an external module to get processed data.

        Args:
            raw_data_list (JSON): list of raw data from external.
        Return:
            mapped_raw_data (JSON): list of processed raw data.
        """
        self.ensure_one()
        lines = self._get_lines_to_sync()
        data_list = json.loads(raw_data_list)
        return lines._get_mapped_raw_data(data_list)

    def create_mapping_batches(self, mapped_raw_data_list):
        """Process mapped raw data and create mapping batches.

        Args:
            mapped_raw_data_list (list): Mapped raw data in JSON format.
        """
        self.env["odoo.mapping.batch"].create(
            {
                "name": self.name,
                "odoo_mapping_id": self.id,
                "raw_data": mapped_raw_data_list,
            }
        )

    def _get_lines_to_sync(self):
        self.ensure_one()
        return self.line_ids.filtered(lambda line: line.sync_field)

    def action_smart_mapping(self):
        """Read sample data and extract fields from raw data.

        Perform matching to map odoo source model fields to external
        keys
        """
        if self.raw_data:
            json_data = json.loads(self.raw_data)
            for key in json_data[0].keys():
                for rec in self.line_ids:
                    if rec.field_name == key:
                        rec.external_key = key

    def action_open_mapping_batches(self):
        action = self.env["ir.actions.actions"]._for_xml_id(
            "bp_odoo_mapping.odoo_mapping_batch_action"
        )
        action["domain"] = [("odoo_mapping_id", "=", self.id)]
        return action

    def action_set_reset(self):
        """Set all batches to Draft state."""
        self.ensure_one()
        self.batch_ids.mapped("batch_operation_ids")._set_draft()

    def delete_mapping_batches(self):
        for rec in self:
            rec.batch_ids.unlink()


class OdooMappingLine(models.Model):
    _name = "odoo.mapping.line"
    _inherit = ["odoo.mapping.mixin"]
    _description = "Odoo Mapping Line"
    _order = "sync_field desc, field_name asc"

    odoo_mapping_id = fields.Many2one("odoo.mapping", ondelete="cascade")
    field_id = fields.Many2one("ir.model.fields")
    field_name = fields.Char("Technical Name", related="field_id.name", store=True)
    field_type = fields.Selection(related="field_id.ttype", store=True)
    field_model = fields.Char("Related Model", related="field_id.relation", store=True)
    relation_field = fields.Char(
        "Relation Field",
        related="field_id.relation_field",
        store=True,
        help="Field used as inverse relation.",
    )
    field_required = fields.Boolean(
        related="field_id.required",
        string="Is Required",
        store=True,
        help="Show if this field is required or not in the Odoo model.",
    )
    external_key = fields.Char()
    sync_field = fields.Boolean(
        help="Select this field to include it in the mapping.",
        default=False,
    )
    is_self_depend = fields.Boolean(default=False)
    is_coupled = fields.Boolean(default=False)
    use_custom_code = fields.Boolean(default=False)
    code = fields.Text("Python Code", default=DEFAULT_PYTHON_CODE)
    related_mapping_id = fields.Many2one(
        "odoo.mapping",
        string="Related Mapping",
        help="Select the mapping that will process the data for this field. "
        "Useful for One2many relations.",
    )

    def name_get(self):
        """Create name pattern including external key and field name."""
        result = []
        for rec in self:
            result.append(
                (
                    rec.id,
                    f"{rec.external_key} -> {rec.field_name}",
                )
            )
        return result

    @api.onchange("use_custom_code")
    def _onchange_use_custom_code(self):
        """When using custom code we dont need to specify external_key."""
        if self.use_custom_code:
            self.external_key = False

    @api.constrains("code")
    def _check_python_code(self):
        """Check Python code syntax.

        Raises:
            ValidationError: if any error is found.
        """
        for rec in self.sudo().filtered("code"):
            msg = test_python_expr(expr=rec.code.strip(), mode="exec")
            if msg:
                raise ValidationError(msg)

    def action_open_code_editor(self):
        """Open code editor view.

        Basically line form view.
        """
        action = self.env["ir.actions.actions"]._for_xml_id(
            "bp_odoo_mapping.odoo_mapping_line_action"
        )
        action["res_id"] = self.id
        return action

    def _get_mapped_raw_data(self, data_list):
        """Return mapped raw data.

        Args:
            data_list (list): List of dictionaries. Each dictionary represents
            one record.
        Return:
            mapped_raw_data (JSON): list of processed raw data.
        """
        dfs = self._get_dfs_from_data(data_list)
        if dfs:
            df = self._concat_dfs(dfs)
            return df.to_json(orient="records", indent=4)

    def _get_dfs_from_data(self, data_list):
        """Create Pandas data frames from data list.

        Call this method from a odoo.mapping.line recordset
        if you want to get the Pandas data frames resulting after
        processing the data list using the Odoo Mapping described
        by those Odoo mapping lines.

        Args:
            data_list (list): list of dictionaries with data coming from
            source. Each dictionary represents one record.

        Returns:
            dfs (list of Pandas data frames): dfs with the data mapped with
            new headers and values depending on the code execution (for the
            lines that requires custom python code), or from another mapping
            (for the one2many lines that requires a related mapping) or from
            the Odoo ID (for the many2one lines).

            This list can be used to create a final data frame with all the
            data; or to be extended by other modules to add more data
            frames or other processing logics. Therefore, this method only
            return the list of data frames and the creation of the final data
            frame is responsibility of the caller.
        """
        dfs = []
        # logger will be muted when this method is called recursively,
        # for example, to process lines in one2many fields; to avoid having
        # too much logs in the console.
        mute_logger = self.env.context.get("mute_logger", False)

        # create pandas data frame from data_list
        if not mute_logger:
            _logger.info("..... Creating Pandas DataFrame")
        df = pd.json_normalize(data_list, sep="_", errors="ignore")

        # pre-process df to clean it
        df = self._clean_df(df)

        # Process lines that require custom code.
        if not mute_logger:
            _logger.info("..... Processing Custom Python Code Lines")
        code_lines_df = self._get_custom_code_lines_df(df)
        if self._is_not_empty_df(code_lines_df):
            dfs.append(code_lines_df)

        # process normal mapping lines (one to one mapping, only change
        # headers names)
        if not mute_logger:
            _logger.info("..... Processing Rename Header Lines")
        renamed_headers_df = self._get_renamed_headers_df(df)
        if self._is_not_empty_df(renamed_headers_df):
            dfs.append(renamed_headers_df)

        # After the headers were changed, process many2one lines, to return
        # the Odoo ID using `id` in raw data to search by
        # `external_id` in Odoo
        if not mute_logger:
            _logger.info("..... Processing Many2one Lines")
        m2o_lines_df = self._get_m2o_lines_df(renamed_headers_df)
        if self._is_not_empty_df(m2o_lines_df):
            dfs.append(m2o_lines_df)

        # Process one2many/many2many lines that require a related mapping.
        if not mute_logger:
            _logger.info("..... Processing One2many/Many2many Lines")
        x2many_lines_df = self._get_o2m_m2m_lines_df(renamed_headers_df)
        if self._is_not_empty_df(x2many_lines_df):
            dfs.append(x2many_lines_df)

        return dfs

    def _clean_df(self, df):
        """Pre-process df to clean it.

        For example removing NaN values or any other pre-
        processing that is required.
        Args:
            df (Pandas df): cleaned df
        """
        fill_values = {
            col: False if pd.api.types.is_numeric_dtype(df[col]) else ""
            for col in df.columns
        }
        df.fillna(value=fill_values, inplace=True)
        return df

    def _is_not_empty_df(self, df):
        """Check if a data frame is not empty.

        Returns:
            boolean: True if df is not empty.
        """
        return df.any().any()

    def _concat_dfs(self, dfs):
        """Concatenate all the data frames in the list.

        Args:
            dfs (list): list of data frames to concatenate.

        Returns:
            df: resulting data frame.
        """
        if not dfs:
            return pd.DataFrame()
        return pd.concat(dfs, axis=1)

    def _get_custom_code_lines_df(self, df):
        """Process lines that required a Python code execution.

        Args:
            df (Pandas data frame): df to process

        Returns:
            df: resulting df with values depending on the code execution.
        """
        code_lines = self.filtered(lambda line: line.use_custom_code)
        if not code_lines:
            return pd.DataFrame()

        keys = code_lines.mapped("field_name")
        new_df_data = []
        for row in df.itertuples():
            result = {}
            for key in keys:
                # custom python code execution expect data as a dict
                data = row._asdict()
                value = code_lines.filtered(
                    lambda line: line.field_name == key
                )._run_python_code(source_data=data)
                result.update({key: value})
            new_df_data.append(result)
        code_df = pd.DataFrame(new_df_data)
        # remove those lines from received df
        if all([column in df.columns for column in code_df.columns]):
            df.drop(columns=code_df.columns, inplace=True)
        return code_df

    def _run_python_code(self, source_data):
        """Execute the python code.

        Args:
            source_data (dict): raw data from the source.
            One single dictionary at the time. If data from source
            is a list of three dictionaries, this function will be
            executed three times, one for each dictionary. And the result
            of each execution will be used as the result of the mapping for
            that line where the function is defined.

        Return:
            result (any): The result of the python code. To be used as the
            result of the mapping for that line where the function is defined.
        """
        self.ensure_one()
        python_tools = {
            "time": tools.safe_eval.time,
            "datetime": tools.safe_eval.datetime,
            "dateutil": tools.safe_eval.dateutil,
            "re": re,
            "print": print,
        }
        exec(self.code.strip(), globals(), locals())
        if "main" not in locals():
            raise ValidationError(
                _(
                    "The code must define a `main` function that returns the "
                    "value to be used."
                )
            )
        return locals()["main"](self.env, self.env.context, source_data, python_tools)

    def _get_renamed_headers_df(self, df):
        """Extract one-to-one mapping lines from df.

        Do it for all the lines where `external_key` is set.
        For these cases, only changing the header's name is required.

        df.rename(columns) method expects a dictionary with the following
        format: {'old_name': 'new_name'}

        Args:
            df (Pandas data frame): df to process

        Returns:
            df: resulting df with new headers and only the series
            that were updated.
        """
        new_df_columns_mapping = {
            line.external_key: line.field_name
            for line in self
            if line.external_key and not line.use_custom_code
        }
        # check if all the columns to be renamed are in the df
        # For example, if we are expecting as external keys:
        # key1, key2 and key3 (all are sync_field=True), but only
        # key1 and key2 are provided in raw_data, then the df will contain
        # only key1 and key2 in columns, but key3 will be in the
        # new_df_columns_mapping and using rename will raise an error.

        # add column in df which does not exist, to avoid error
        for key in list(new_df_columns_mapping.keys()):
            if key not in list(df.columns.values):
                df[key] = False

        if all([key in df.columns for key in new_df_columns_mapping.keys()]):
            return df.rename(columns=new_df_columns_mapping)[
                new_df_columns_mapping.values()
            ]
        # return original df from params if no columns to rename
        return df

    def _get_m2o_lines_df(self, df):
        """Process lines that require a many2one mapping.

        For all many2one lines, use the `id` field from raw data to search
        the odoo records using the `external_id` field.

        Exclude lines that require custom code. It could happen that a Many2one
        is getting its value from a Custom Python code, and ont this case
        it will have priority over the Many2one mapping.

        Args:
            df (Pandas data frame): df to process

        Returns:
            df: resulting df with new Odoo IDs.
        """
        m2o_lines = self.filtered(
            lambda line: line.field_type == "many2one" and not line.use_custom_code
        )
        if not m2o_lines:
            return pd.DataFrame()

        dfs = []
        for line in m2o_lines:
            if line.field_name not in df.columns:
                continue
            series = df[line.field_name]

            odoo_ids = self.env[line.field_model].search(
                [("external_id", "in", series.tolist())]
            )
            mapping = {str(record.external_id): record.id for record in odoo_ids}
            new_df = series.apply(
                lambda external_id: int(mapping.get(external_id))
                if mapping.get(external_id) is not None
                else False
            )
            dfs.append(new_df)
        if dfs:
            res_df = pd.concat(dfs, axis=1)
            # remove columns from df using keys as header name
            df.drop(columns=res_df.columns, inplace=True)
            return res_df
        return pd.DataFrame()

    def _get_o2m_m2m_lines_df(self, df):
        """Process lines that require a one2many and many2many mapping.

        Exclude lines that require custom code. It could happen that a One2many
        is getting its value from a Custom Python code, and ont this case
        it will have priority over the selected Odoo mapping.

        Args:
            df (Pandas data frame): df to process

        Returns:
            df: resulting df with new Odoo IDs.
        """
        o2m_m2m_lines = self.filtered(
            lambda line: line.field_type in ("one2many", "many2many")
            and not line.use_custom_code
            and line.related_mapping_id
        )
        if not o2m_m2m_lines:
            return pd.DataFrame()

        keys = o2m_m2m_lines.mapped("field_name")
        new_df_data = []
        for row in df.itertuples():
            result = {}
            for key in keys:
                # get row data to process it using the mapping specified
                # in the current mapping line
                data = row._asdict()
                if not data[key]:
                    continue
                line = o2m_m2m_lines.filtered(lambda line: line.field_name == key)
                mapping_id = line.related_mapping_id
                # call the same function recursively to process the data,
                # and mute the logger to avoid having too much logs in the
                # console.
                value = mapping_id.with_context(mute_logger=True).get_mapped_raw_data(
                    json.dumps(data[key])
                )
                result.update({key: json.loads(value)})
            new_df_data.append(result)
        res_df = pd.DataFrame(new_df_data)
        # remove those lines from renamed_headers_df
        df.drop(columns=res_df.columns, inplace=True)
        return res_df


class OdooMappingBatch(models.Model):
    _name = "odoo.mapping.batch"
    _description = "Odoo Mapping Batch"

    name = fields.Char()
    company_id = fields.Many2one(
        "res.company",
        default=lambda self: self.env.company,
    )
    odoo_mapping_id = fields.Many2one("odoo.mapping", ondelete="cascade")
    model_id = fields.Many2one(
        "ir.model",
        related="odoo_mapping_id.model_id",
        store=True,
    )
    raw_data = fields.Text("Sample Raw Data", help="Odoo ready data")
    error_msg = fields.Text()
    total_records = fields.Integer(compute="_compute_total_records", store=True)
    state = fields.Selection(
        [("draft", "Draft"), ("done", "Done"), ("failed", "Failed")],
        compute="_compute_state",
        store=True,
    )
    batch_operation_ids = fields.One2many(
        "odoo.mapping.batch.operation", "odoo_mapping_batch_id"
    )
    operations_count = fields.Integer(
        compute="_compute_operations_count",
        string="Operations",
    )

    @api.depends("batch_operation_ids.state")
    def _compute_state(self):
        for rec in self:
            if not rec.batch_operation_ids:
                state = "draft"
            else:
                state = (
                    "done"
                    if all(
                        operation.state == "done"
                        for operation in rec.batch_operation_ids
                    )
                    else "failed"
                    if any(
                        operation.state == "failed"
                        for operation in rec.batch_operation_ids
                    )
                    else "draft"
                )
            rec.state = state

    def _compute_operations_count(self):
        for rec in self:
            rec.operations_count = len(rec.batch_operation_ids)

    def action_open_batch_operations(self):
        action = self.env["ir.actions.actions"]._for_xml_id(
            "bp_odoo_mapping.odoo_mapping_batch_operation_action"
        )
        action["domain"] = [("odoo_mapping_batch_id", "=", self.id)]
        return action

    @api.depends("raw_data")
    def _compute_total_records(self):
        """Compute how many records are in the batch."""
        for rec in self:
            total = 0
            if rec.raw_data:
                total = len(json.loads(rec.raw_data))
            rec.total_records = total

    def create(self, values):
        res = super().create(values)
        res._create_batch_operations()
        return res

    def process_all_operations(self):
        """Process all the Operations in the batch.

        Skip if the state is Done. For some cases, like Documents, some
        batches could be already processed previously, and when we call
        this method again we should avoid processing already Done
        operations.
        """
        for rec in self.filtered(lambda batch: batch.state != "done"):
            for operation in rec.batch_operation_ids:
                operation.process()

    def _create_batch_operations(self):
        for rec in self:
            raw_data = json.loads(rec.raw_data)
            create_operation = []
            core_update_operation = []
            for data in raw_data:
                if "create_date" in data and "external_id" in data:
                    core_update_operation.append(
                        {
                            "create_date": data.pop("create_date"),
                            "external_id": data.get("external_id"),
                        }
                    )
                create_operation.append(data)
            # create batch operations
            if create_operation:
                self.env["odoo.mapping.batch.operation"].create(
                    {
                        "odoo_mapping_batch_id": rec.id,
                        "operation_type": "create",
                        "raw_data": json.dumps(create_operation, indent=4),
                    }
                )
            if core_update_operation:
                self.env["odoo.mapping.batch.operation"].create(
                    {
                        "odoo_mapping_batch_id": rec.id,
                        "operation_type": "core_update",
                        "raw_data": json.dumps(core_update_operation, indent=4),
                    }
                )


class OdooMappingBatchOperation(models.Model):
    _name = "odoo.mapping.batch.operation"
    _description = "Odoo Mapping Batch Operation"

    name = fields.Char(
        compute="_compute_name",
        store=True,
    )
    odoo_mapping_batch_id = fields.Many2one("odoo.mapping.batch", ondelete="cascade")
    operation_type = fields.Selection(
        [("create", "Create"), ("core_update", "Core Update")],
        default="create",
        help="Select the operation type to perform on the records.\n"
        "- Create: Create new records in Odoo.\n"
        "- Core Update: Update core fields like `create_date`, `write_date`,"
        "etc",
    )
    state = fields.Selection(
        [("draft", "Draft"), ("done", "Done"), ("failed", "Failed")],
        default="draft",
    )
    error_msg = fields.Text()
    raw_data = fields.Text("Sample Raw Data", help="Odoo ready data", readonly=True)
    odoo_mapping_id = fields.Many2one(
        "odoo.mapping",
        related="odoo_mapping_batch_id.odoo_mapping_id",
        store=True,
    )
    total_records = fields.Integer(compute="_compute_total_records", store=True)

    @api.depends("raw_data")
    def _compute_total_records(self):
        """Compute how many records are in the batch."""
        for rec in self:
            total = 0
            if rec.raw_data:
                total = len(json.loads(rec.raw_data))
            rec.total_records = total

    @api.depends("operation_type", "odoo_mapping_batch_id")
    def _compute_name(self):
        for rec in self:
            rec.name = f"{rec.odoo_mapping_batch_id.name} - {rec.operation_type}"

    def process(self):
        for rec in self:
            # update context to add `migration` key
            rec = rec.with_context(migration=True, no_reset_password=True)
            if rec.operation_type == "create":
                rec.process_create_operation()
            elif rec.operation_type == "core_update":
                rec.process_core_update_operation()
            _logger.info("..... Odoo Records created.")

    def process_create_operation(self):
        """Create Odoo records using Odoo ready data.

        We can implement custom creation process for every model. Just
        create method `process_create_operation` in the model and
        process the list of data as you need.
        """
        try:
            self.ensure_one()
            _logger.info("..... Preparing data to create Odoo records")
            datas = json.loads(self.raw_data)
            line_ids = self.odoo_mapping_id.line_ids.filtered(lambda x: x.sync_field)
            o2m_m2m_lines = line_ids.filtered(
                lambda line: line.field_type in ("one2many", "many2many")
                and not line.use_custom_code
                and line.related_mapping_id
            )
            o2m_m2m_keys = o2m_m2m_lines.mapped("field_name")
            create_values = []
            for data in datas:
                for key in o2m_m2m_keys:
                    if data.get(key):
                        update_list = [Command.create(d) for d in data[key]]
                        data[key] = update_list
                create_values.append(data)
            if create_values:
                total = len(create_values)
                _logger.info(f"..... Creating {total} Odoo records")
                model = self.env[self.odoo_mapping_id.model_id.model]
                if hasattr(model, 'process_create_operation'):
                    _logger.info('..... Running custom create operation')
                    model.process_create_operation(create_values)
                    self._set_done()
                    self.env.cr.commit()
                else:
                    model.create(create_values)
                    self._set_done()
                    self.env.cr.commit()
        except Exception as e:
            self._set_failed(f"{e}")

    def process_core_update_operation(self):
        try:
            self.ensure_one()
            _logger.info("..... Performing core update operation")
            model_name = self.odoo_mapping_id.model_id.model.replace(".", "_")
            json_data = json.loads(self.raw_data)
            update_queries = []
            for record in json_data:
                external_id = record.get("external_id")
                create_date = record.get("create_date")
                query = (
                    f"UPDATE {model_name} SET create_date = '{create_date}' "
                    f"WHERE external_id = {external_id}"
                )
                update_queries.append(query)
            bulk_query = ";".join(update_queries)
            self.env.cr.execute(bulk_query)
            # TODO: revisit this later, it was needed to commit, because
            # some global post-create process needed this data to be
            # already committed.
            self.env.cr.commit()
            self._set_done()
        except Exception as e:
            self._set_failed(f"{e}")

    def _set_draft(self):
        """Set the state of the resource to draft."""
        for rec in self:
            rec.write(
                {
                    "state": "draft",
                    "error_msg": False,
                }
            )

    def _set_done(self):
        """Set the state of the resource to done."""
        for rec in self:
            rec.write(
                {
                    "state": "done",
                }
            )

    def _set_failed(self, error_message):
        """Set the state of the batch to failed."""
        for rec in self:
            rec.write(
                {
                    "state": "failed",
                    "error_msg": f"{error_message}",
                }
            )
