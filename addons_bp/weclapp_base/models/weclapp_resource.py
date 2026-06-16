# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

import json
import logging
import math
import queue
import threading

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

# We define a queue for threads to execute them sequentially
resource_run_master_queue = queue.Queue()


def worker():
    while True:
        item = resource_run_master_queue.get()
        item()


# Turn-on the worker thread.
threading.Thread(target=worker, daemon=True).start()


class WeclappResourceGroup(models.Model):
    _name = "weclapp.resource.group"
    _description = "Weclapp Resource Group"
    _order = "sequence asc"

    sequence = fields.Integer(default=10)
    name = fields.Char(required=True)
    resource_ids = fields.Many2many("weclapp.resource")
    state = fields.Selection(
        [("draft", "Draft"), ("failed", "Failed"), ("done", "Done")],
        compute="_compute_state",
    )
    process_date = fields.Datetime()
    stage = fields.Selection(
        [('planning', 'Planning'), ('ready', 'Ready To Process'), ('done', 'Done')],
        compute="_compute_stage",
    )
    important_warning = fields.Char()

    @api.depends("resource_ids.state")
    def _compute_state(self):
        """Compute the state of the resource group."""
        for rec in self:
            state = (
                "failed"
                if any(
                    resource.state in ("fetch_error", "mapping_error")
                    for resource in rec.resource_ids
                )
                else "done"
                if all(resource.state == "done" for resource in rec.resource_ids)
                else "draft"
            )
            rec.state = state

    @api.depends("resource_ids.total_records", "resource_ids.state")
    def _compute_stage(self):
        """Compute the state of the resource group."""
        for rec in self:
            stage = (
                "done"
                if all(resource.state == "done" for resource in rec.resource_ids)
                else "ready"
                if all(resource.total_records != 0 for resource in rec.resource_ids)
                else "planning"
            )
            rec.stage = stage

    def process_resource_group(self):
        for resource in self.resource_ids:
            _logger.info(f"###### Processing Resource: {resource.name} Queued")
            resource.master_run()
        self._set_done()

    def action_reset_resource_group(self):
        for rec in self:
            rec.resource_ids.action_reset()

    def _set_done(self):
        self.process_date = fields.Datetime.now()

    def action_prepare_resources(self):
        """This function counts the resources that do not loop over a resource."""
        self.ensure_one()
        for resource in self.resource_ids.filtered(lambda r: not r.loop_over_resource):
            resource._count_incoming_records_thread()


class WeclappResource(models.Model):
    _name = "weclapp.resource"
    _inherit = ["weclapp.connector.mixin", "mail.thread", "mail.activity.mixin"]
    _description = "Weclapp Resource"
    _order = "sequence asc"

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    resource_name = fields.Char(
        required=True,
        help="Name of this record in Weclapp. Used in the endpoints "
        "related to this records. For example: salesInvoice, purchaseOrder, "
        "article, etc.",
    )
    key_extraction_pattern = fields.Char(
        help="Path of keys inside Weclapp for data wanted as batches for "
        "this resource separated with a slash. Example (items/articles). "
        "Leave empty if data is fetched as intended."
    )
    total_records = fields.Integer(
        readonly=True,
        help="Total number of records exists of this resource in Weclapp.",
    )
    resource_group_ids = fields.Many2many(
        "weclapp.resource.group",
        "weclapp_resource_weclapp_resource_group_rel",
        "weclapp_resource_id",
        "weclapp_resource_group_id",
    )
    total_fetch_records = fields.Integer(compute="_compute_total_fetch_records")
    fetch_start_date = fields.Datetime()
    fetch_end_date = fields.Datetime()
    fetch_duration = fields.Float(
        string="Fetch Duration (minutes)",
        compute="_compute_fetch_duration",
        store=True,
    )
    records_per_batch = fields.Integer(
        help="Specify how many records you want to fetch per Batch."
    )
    pagination_mode = fields.Selection(
        [("auto", "Auto"), ("manual", "Manual")],
        default="auto",
        help="Select pagination mode.\n"
        "- Auto: Fetch all the records in pages of `records_per_batch`. "
        "Process is automatic until all records are fetched.\n"
        "- Manual: Fetch a total of `records_per_batch` from one single page.",
    )
    pages = fields.Integer(
        compute="_compute_pages",
        store=True,
        help="Pages to be created, depending on Record per Batch and "
        "the Total of Records",
    )
    start_page = fields.Integer(
        string="Starting from Page",
        default=1,
        help="Page to start the Auto pagination mode. Useful when you want "
        "to fetch from a specific page.",
    )
    page = fields.Integer(
        default=1, help="Page to fetch (only valid for manual pagination mode)"
    )
    batch_ids = fields.One2many("weclapp.resource.batch", "resource_id")
    batch_count = fields.Integer(
        compute="_compute_batch_count",
        help="How many batches created after fetching",
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("fetch_error", "Fetch Error"),
            ("fetched", "Fetched"),
            ("mapping_error", "Mapping Error"),
            ("done", "Done"),
        ],
        compute="_compute_state",
        readonly=False,
        store=True,
    )
    error_message = fields.Text()
    odoo_model_id = fields.Many2one("ir.model", required=False, ondelete="cascade")
    fetch_record_limit = fields.Integer(
        default=1000, help="Maximum records that can be fetched by page."
    )
    loop_over_resource = fields.Boolean(
        help="This is a resource that is going to be call several times "
        "for every record of another resource. For example: comments in "
        "Tickets."
    )
    weclapp_resource_id = fields.Many2one("weclapp.resource")
    loop_pages = fields.Integer(
        compute="_compute_loop_pages",
        help="When doing loop operations (Fetch) the total of batches "
        "of the Weclapp Resource that is being looped over, will be the "
        "amount of pages to fetch.",
    )
    odoo_mapping_id = fields.Many2one(
        "odoo.mapping", help="Select the mapping to process this resource."
    )
    run_start_date = fields.Datetime("Master Run Start")
    run_end_date = fields.Datetime("Master Run End")
    run_duration = fields.Float(
        string="Master Run Duration (minutes)",
        compute="_compute_master_run_duration",
        store=True,
    )
    log_ids = fields.One2many("weclapp.resource.log", "resource_id")

    @api.constrains("loop_over_resource", "key_extraction_pattern")
    def check_key_extraction_in_loop_fetch(self):
        if (
            self.key_extraction_pattern
            and self.key_extraction_pattern.strip() != ''
            and self.loop_over_resource
        ):
            raise ValidationError(
                "Key extraction does not work with looping over resource!"
            )

    @api.constrains("records_per_batch")
    def check_records_per_batch(self):
        if self.records_per_batch > self.fetch_record_limit:
            raise ValidationError("Records per batch can not exceed fetch limit!")

    @api.depends("records_per_batch", "total_records")
    def _compute_pages(self):
        for rec in self:
            pages = 0
            if rec.records_per_batch and rec.total_records:
                pages = math.ceil(rec.total_records / rec.records_per_batch)
            rec.pages = pages

    def _compute_loop_pages(self):
        for rec in self:
            loop_pages = 0
            if rec.loop_over_resource and rec.weclapp_resource_id:
                loop_pages = len(rec.weclapp_resource_id.batch_ids)
            rec.loop_pages = loop_pages

    @api.depends("run_start_date", "run_end_date")
    def _compute_master_run_duration(self):
        for rec in self:
            duration = 0.0
            if rec.run_start_date and rec.run_end_date:
                start = rec.run_start_date
                end = rec.run_end_date
                start_date = fields.Datetime.from_string(start)
                end_date = fields.Datetime.from_string(end)
                duration = (end_date - start_date).total_seconds() / 60.0
            rec.run_duration = duration

    @api.depends("fetch_start_date", "fetch_end_date")
    def _compute_fetch_duration(self):
        for rec in self:
            duration = 0.0
            if rec.fetch_start_date and rec.fetch_end_date:
                start = rec.fetch_start_date
                end = rec.fetch_end_date
                start_date = fields.Datetime.from_string(start)
                end_date = fields.Datetime.from_string(end)
                duration = (end_date - start_date).total_seconds() / 60.0
            rec.fetch_duration = duration

    @api.depends("batch_ids.state", "error_message", "fetch_end_date")
    def _compute_state(self):
        """Compute the state of the resource."""
        for rec in self:
            state = (
                "fetch_error"
                if rec.error_message
                else "fetched"
                if rec.fetch_end_date
                else "draft"
            )
            if rec.batch_ids:
                if all(batch.state == "done" for batch in rec.batch_ids):
                    state = "done"
                elif any(batch.state == "failed" for batch in rec.batch_ids):
                    state = "mapping_error"
            rec.state = state

    def _compute_total_fetch_records(self):
        """Compute how many records have been fetched."""
        for rec in self:
            rec.total_fetch_records = sum(
                rec.batch_ids.filtered(
                    lambda batch: batch.company_id == self.env.company
                ).mapped("total_records")
            )

    def _compute_batch_count(self):
        """Return count of batches created."""
        for rec in self:
            rec.batch_count = len(
                rec.batch_ids.filtered(
                    lambda batch: batch.company_id == self.env.company
                )
            )

    def action_fetch(self):
        """Fetch Data from Weclapp."""
        # TODO: We have stopped the threading from this function because
        # it leads to concurrency issues but
        # we might want to implement a queue that executes one thread
        # at a time and each thread should be
        # responsible for a set of pages or one page only to avoid timeouts,
        # large data sets, cpu peeks
        self._do_fetch()

    def _do_fetch(self):
        try:
            success = True
            start = fields.Datetime.now()
            if not self.loop_over_resource:
                if self.total_fetch_records >= self.total_records:
                    raise ValidationError(
                        "All the records have already been fetched! "
                        "Click on Reset to fetch again."
                    )

                if not self.total_records:
                    raise ValidationError(
                        "Click 'Count' to get total records before fetch! "
                    )

            if not self.records_per_batch:
                self.records_per_batch = self.fetch_record_limit

            total_pages = int(math.ceil(self.total_records / self.records_per_batch))
            loop_over_ids = self._get_loop_over_ids()
            resource_name = self.weclapp_resource_id.resource_name
            fetch_mode = "loop" if self.loop_over_resource else "normal"
            fetch_data = {
                "total_pages": total_pages,
                "manual_mode_page": self.page,
                "records_per_page": self.records_per_batch,
                "pagination_mode": self.pagination_mode,
                "start_page": self.start_page,
                "fetch_mode": fetch_mode,
                "loop_resource_name": resource_name,
                "loop_over_ids": loop_over_ids,
                "resource_id": self,
                "loop_pages": self.loop_pages,
            }
            self.fetch_resource(self.resource_name, **fetch_data)
        except Exception as e:
            _logger.error(f"#### Error on Fetch: {e}")
            success = False
            self.env.cr.rollback()
            self._set_fetch_failed(e)
        finally:
            if success:
                end = fields.Datetime.now()
                self.write(
                    {
                        "fetch_start_date": start,
                        "fetch_end_date": end,
                    }
                )
                self._set_fetched()
            else:
                self.write({"state": "fetch_error"})

    def action_fetch_thread(self):
        with self.pool.cursor() as new_cr:
            try:
                self = self.with_env(self.env(cr=new_cr))
                success = True
                start = fields.Datetime.now()
                if not self.loop_over_resource:
                    if self.total_fetch_records >= self.total_records:
                        raise ValidationError(
                            "All the records have already been fetched! "
                            "Click on Reset to fetch again."
                        )

                    if not self.total_records:
                        raise ValidationError(
                            "Click 'Count' to get total records before fetch! "
                        )

                if not self.records_per_batch:
                    self.records_per_batch = self.fetch_record_limit

                total_pages = int(
                    math.ceil(self.total_records / self.records_per_batch)
                )
                loop_over_ids = self._get_loop_over_ids()
                resource_name = self.weclapp_resource_id.resource_name
                fetch_mode = "loop" if self.loop_over_resource else "normal"
                fetch_data = {
                    "total_pages": total_pages,
                    "manual_mode_page": self.page,
                    "records_per_page": self.records_per_batch,
                    "pagination_mode": self.pagination_mode,
                    "start_page": self.start_page,
                    "fetch_mode": fetch_mode,
                    "loop_resource_name": resource_name,
                    "loop_over_ids": loop_over_ids,
                    "resource_id": self,
                    "loop_pages": self.loop_pages,
                }
                self.fetch_resource(self.resource_name, **fetch_data)
            except Exception as e:
                _logger.error(f"#### Error on Fetch Thread: {e}")
                success = False
                new_cr.rollback()
                self._set_fetch_failed(e)
            finally:
                if success:
                    end = fields.Datetime.now()
                    self.write(
                        {
                            "fetch_start_date": start,
                            "fetch_end_date": end,
                        }
                    )
                    self._set_fetched()
                else:
                    self.write({"state": "fetch_error"})

    def _get_loop_over_ids(self):
        if not self.loop_over_resource:
            return []

        loop_over_ids = []
        for batch in self.weclapp_resource_id.batch_ids:
            datas = json.loads(batch.raw_data)
            for data in datas:
                loop_over_ids.append(data["id"])
        return loop_over_ids

    def action_count_incoming_records(self):
        count_thread = threading.Thread(
            target=self._count_incoming_records_thread, args=()
        )
        count_thread.start()

    def _count_incoming_records_thread(self):
        """Get records amount of this Weclapp resource.

        Do it in a separate thread to avoid UI crash, as loop count
        might be heavy.
        """
        with self.pool.cursor() as new_cr:
            try:
                self = self.with_env(self.env(cr=new_cr))
                success = True
                error = False
                _logger.info("..... Starting Count Thread.")
                loop_over_ids = self._get_loop_over_ids()
                total = self.count_resource(
                    self.resource_name,
                    loop_resource_name=self.weclapp_resource_id.resource_name,
                    loop_over_ids=loop_over_ids,
                )
                values = {
                    "total_records": total,
                }
                # update `records_per_batch` if it is not set, to avoid
                # overwriting any user input from before.
                if not self.records_per_batch:
                    values.update(
                        {
                            "records_per_batch": self.fetch_record_limit,
                        }
                    )
                self.write(values)
                self._set_fetched()
            except Exception as e:
                _logger.error(f"#### Error on Count Thread: {e}")
                success = False
                error = e
                new_cr.rollback()
            finally:
                if not success:
                    self._set_fetch_failed(error)

    def action_view_resource_batch(self):
        action = self.env["ir.actions.actions"]._for_xml_id(
            "weclapp_base.weclapp_resource_batch_action"
        )
        action["domain"] = [("resource_id", "=", self.id)]
        action["context"] = {"create": True, "default_resource_id": self.id}
        return action

    def action_reset(self):
        """Reset the Weclapp Resource.

        By reset we mean delete all the fetched batches to start again.
        """
        for rec in self:
            rec.sudo()._set_draft()

    def _set_draft(self):
        self.ensure_one()
        self.write(
            {
                "state": "draft",
                "fetch_start_date": False,
                "fetch_end_date": False,
            }
        )
        # TODO check this: suppose two records with the same mapping, for
        # example: Sales and Purchase invoices Documents. Both have the same
        # mapping (Attachments), but if we reset Sales Invoices it will delete
        # also the mapping.batches of Purchase Invoices.
        # Maybe link the resource to the created batches? but keep in mind we
        # want/need to keep bp_odoo_mapping as generic as possible.
        self.batch_ids.action_set_reset()
        self.batch_ids.unlink()

    def _set_fetch_failed(self, error_message):
        for rec in self:
            rec.error_message = f"{error_message}"

    def _set_fetched(self):
        for rec in self:
            rec.write(
                {
                    "fetch_end_date": fields.Datetime.now(),
                    "error_message": False,
                }
            )

    def master_run(self):
        """Execute all the actions in one go in a separate thread to avoid UI crash."""
        # We queue threads becuase we don't want two threads
        # to run at the same time because of dependencies and concurrencies
        # TODO: Check if this has side effects
        resource_run_master_queue.put(self.master_run_thread)

    def master_run_thread(self):
        """Creates odoo records on one click.

        Executes all functions in one go to perform all actions needed
        to create Odoo records.
        """
        with self.pool.cursor() as new_cr:
            self = self.with_env(self.env(cr=new_cr))
            try:
                ctx = {
                    "migration": True,
                    "no_reset_password": True,
                    "master_run_resource_name": self.resource_name,
                    "master_run_loop_over_resource": self.loop_over_resource,
                    "master_run_loop_resource": self.weclapp_resource_id,
                }
                context = self.env.context.copy()
                context.update(ctx)
                self = self.with_context(context)
                success = True
                self.action_fetch()
                _logger.info("Batches processing started...")
                for batch in self.batch_ids:
                    batch.process_raw_data()
                    batch.odoo_mapping_id.process_all_mapping_batches()
                # TODO: check if its OK to do commit here. What happens if we
                # are processing many batches and one of them fails? So far we
                # are not filtering to process only draft/failed batches.
                # Either we avoid commit here or we filter the batches.
                new_cr.commit()
            except Exception as e:
                _logger.error(f"#### Error on Master Run Thread: {e}")
                success = False
                new_cr.rollback()
            finally:
                # TODO: check this again, we are just passing.
                if success:
                    pass
                else:
                    self.write({"state": "mapping_error"})
                # Dequeue Item
                resource_run_master_queue.task_done()


class WeclappResourceLog(models.Model):
    _name = "weclapp.resource.log"
    _description = "Weclapp Resource Log"

    message = fields.Text()
    resource_id = fields.Many2one("weclapp.resource", ondelete="cascade")
    date = fields.Datetime(default=fields.Datetime.now)
    company_id = fields.Many2one(
        "res.company",
        default=lambda self: self.env.company,
    )

    def action_fixed(self):
        self.unlink()


class WeclappResourceBatch(models.Model):
    _name = "weclapp.resource.batch"
    _description = "Weclapp Resource Batch"

    name = fields.Char()
    company_id = fields.Many2one(
        "res.company",
        default=lambda self: self.env.company,
    )
    resource_id = fields.Many2one("weclapp.resource", ondelete="cascade")
    raw_data = fields.Text(readonly=True)
    total_records = fields.Integer(
        compute="_compute_total_records",
        store=True,
    )
    state = fields.Selection(
        [("draft", "Draft"), ("done", "Mapped"), ("failed", "Failed")],
        default="draft",
    )
    error_message = fields.Text()
    odoo_mapping_id = fields.Many2one(
        related="resource_id.odoo_mapping_id",
        store=True,
    )
    page = fields.Integer(help="Page number of this batch.")
    page_records = fields.Integer(
        help="Records used in the page that created this batch."
    )

    @api.depends("raw_data")
    def _compute_total_records(self):
        """Compute how many records are in the batch."""
        for rec in self:
            total = 0
            if rec.raw_data:
                total = len(json.loads(rec.raw_data))
            rec.total_records = total

    def process_raw_data(self):
        if not self.resource_id.odoo_model_id:
            raise ValidationError(
                _("There is no Odoo Model selected for this resource.")
            )

        mapping_id = self.odoo_mapping_id
        if not mapping_id:
            raise ValidationError(
                _(
                    f"There is no Mapping for this resource {self} "
                    "Please select it under the Mapping Settings section"
                )
            )
        try:
            mapping_id.process_incoming_raw_data(self.raw_data)
            self.odoo_mapping_id = mapping_id.id
            self._set_done()
            _logger.info("..... Raw data processed successfully.")
        except Exception as e:
            self._set_failed(f"{e}")

    def action_open_odoo_mapping(self):
        action = self.env["ir.actions.actions"]._for_xml_id(
            "bp_odoo_mapping.odoo_mapping_action"
        )
        action["res_id"] = self.odoo_mapping_id.id
        action["views"] = [(False, "form")]
        return action

    def _set_done(self):
        """Set the state of the batch to done."""
        for rec in self:
            rec.state = "done"

    def _set_failed(self, error_message):
        """Set the state of the batch to failed."""
        for rec in self:
            rec.write(
                {
                    "state": "failed",
                    "error_message": f"{error_message}",
                }
            )

    def action_set_reset(self):
        """Set the state of the batch to draft."""
        for rec in self:
            rec._unlink_mapping_batches()
            rec._set_reset()

    def _unlink_mapping_batches(self):
        """Unlink all the batches in the related."""
        for rec in self:
            mappings = rec.mapped("odoo_mapping_id")
            if mappings:
                mappings.delete_mapping_batches()
                mappings.action_set_reset()

    def _set_reset(self):
        """Set the state of the batch to draft."""
        self.ensure_one()
        self.write(
            {
                "state": "draft",
                "error_message": False,
            }
        )
