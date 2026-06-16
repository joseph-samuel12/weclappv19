# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

import json
import logging
from urllib.parse import urljoin

import requests
from odoo import _, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class WeclappConnectorMixin(models.AbstractModel):
    _name = "weclapp.connector.mixin"
    _description = "Weclapp Connector mixin"

    def _get_credentials(self):
        """Get Connection Credentials and Headers.

        Returns:
            tuple: authentication_token, tenant_url, headers
        """
        auth_token = self.env.company.weclapp_api_token
        if not auth_token:
            raise ValidationError(
                "Authentication Token missing!"
                + " Please check General Settings -> Weclapp"
            )

        tenant_url = self.env.company.weclapp_url
        if not tenant_url:
            raise ValidationError(
                "URL missing! Please check General Settings -> Weclapp"
            )
        return tenant_url, {"AuthenticationToken": auth_token}

    def action_test_connection(self):
        """Test if weclapp connection is setup successfully or not."""
        tenant_url, headers = self._get_credentials()
        test_url = urljoin(tenant_url + "/", "article/count")
        connection_successful = requests.get(test_url, headers=headers)
        if connection_successful.status_code == 200:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "type": "success",
                    "message": _("Connection successful!"),
                    "next": {"type": "ir.actions.act_window_close"},
                },
            }
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "danger",
                "message": _("Connection error! Check your credentials."),
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    def fetch_resource(
        self,
        resource_name,
        **kwargs,
    ):
        """Fetch resource data from Weclapp.

        Normal fetch will fetch the total of records per page depending on
        the total of records and the records per page specified by the user.

        For loop fetch the total of records per batches is not sure to be the
        `records_per_page`. What its sure is that only the amount
        `records_per_page` will be processed for every page, but the total
        of records per page will depend on how many records exist for every
        entity.

        Args:
            resource_name (char): resource name. E.g: purchaseOrder
            kwargs (dict): keyword arguments to be used in fetch process.

        Returns:
            dict: fetched data in pages.
            E.g: {
                1: [{...}, {...}],
                2: [{...}, {...}],
                3: [{...}, {...}],
            }
        """
        try:
            tenant_url, headers = self._get_credentials()
            pagination_mode = kwargs.get("pagination_mode", "auto")
            if pagination_mode == "manual":
                self._fetch_single_page(
                    tenant_url=tenant_url,
                    headers=headers,
                    resource_name=resource_name,
                    **kwargs,
                )
            elif pagination_mode == "auto":
                self._fetch_multiple_pages(
                    tenant_url,
                    headers,
                    resource_name,
                    **kwargs,
                )
        except Exception as e:
            raise ValidationError(e)

    def _fetch_single_page(self, tenant_url, headers, resource_name, **kwargs):
        try:
            records_per_page = kwargs.get("records_per_page", 1000)
            fetch_mode = kwargs.get("fetch_mode", "normal")
            page_index = kwargs.get("page_index", 1)
            # page number called from _fetch_multiple_pages has priority
            page_number = kwargs.get("page_number") or kwargs.get("manual_mode_page")
            logger_page = page_index if page_index == page_number else page_number
            _logger.info(f".... Fetching page {logger_page}")
            data = {}
            url = (
                f"{resource_name}?page={page_number}" + f"&pageSize={records_per_page}"
            )
            resource_url = urljoin(tenant_url + "/", url)
            if fetch_mode == "normal":
                response = requests.get(resource_url, headers=headers)
                if response.status_code == 200:
                    response_data = response.json()["result"]
                    data = {page_index: self._extract_key_data(response_data)}
                else:
                    response.raise_for_status()
            elif fetch_mode == "loop":
                loop_over_ids = kwargs.get("loop_over_ids")
                loop_resource_name = kwargs.get("loop_resource_name")
                start = (page_index - 1) * records_per_page
                end = start + records_per_page
                sub_loop = loop_over_ids[start:end]
                if not sub_loop:
                    _logger.info("..... No records to fetch on this page.")
                else:
                    # Do it only when sub_loop is not empty. As we can not
                    # control that users will use the same records per page
                    # in loop fetch as the amount used to created the batches
                    # of the resource to be looped over, it will happen that
                    # at some point the indexes used to sub_loop will be out
                    # of range. This will not break the process, but will
                    # return an empty list instead.
                    total = len(sub_loop)
                    for index, entity_id in enumerate(sub_loop, start=1):
                        _logger.info(f".... Fetching in loop {index}/{total}")
                        url = urljoin(tenant_url + '/', f"{resource_name}")
                        loop_url = (
                            f'{url}?entityId={entity_id}'
                            f'&entityName={loop_resource_name}'
                        )
                        response = requests.get(
                            loop_url,
                            headers=headers,
                        )
                        if response.status_code == 200:
                            # TODO: check is we have any content. If response
                            # data is empty, we can continue to the next loop
                            response_data = response.json()["result"]
                            if page_index not in data:
                                data.update({page_index: response_data})
                            else:
                                for d in response_data:
                                    data[page_index].append(d)
                        else:
                            response.raise_for_status()
            if not self.env.context.get("skip_create_batch"):
                self._create_resource_batch(
                    data,
                    resource_id=kwargs.get("resource_id"),
                    batch_page=page_number,
                    page_records=records_per_page,
                )
            del data
        except Exception as e:
            _logger.error("###########  Error on Fetching Data. %s" % str(e))
            self._create_fetch_error_log(e, resource_name)

    def _extract_key_data(self, data):
        """This function processes raw data according to the list of keys it receives to
        extract the needed data from raw data and return it as a list of dicts.

        This is needed because, sometime the information that we need is
        in a nested dictionary. With this function we can specify where
        is the important key; e.g: key1/key2/key3 where key3 holds the
        data we want to use for creating the batches.
        """
        final_extracted_result = data
        if self.key_extraction_pattern and self.key_extraction_pattern.strip():
            keys = self.key_extraction_pattern.split('/')
            for key in keys:
                temp_set = []
                final_destination = key == keys[-1]
                for raw_record in final_extracted_result:
                    temp_set += (
                        raw_record.get(key, [])
                        if not final_destination
                        else raw_record.get(key, [])
                    )
                final_extracted_result = temp_set
        return final_extracted_result

    def _create_resource_batch(self, data, resource_id, batch_page, page_records):
        create_values = []
        for page in data:
            create_values = [
                {
                    "name": resource_id.name,
                    "resource_id": resource_id.id,
                    "raw_data": json.dumps(data[page], indent=4, sort_keys=True),
                    "page": batch_page,
                    "page_records": page_records,
                }
            ]
        if create_values:
            _logger.info(".... Creating batches")
            self.env["weclapp.resource.batch"].create(create_values)
            del create_values
            self.env.cr.commit()
            _logger.info(".... Batches Created")

    def _fetch_multiple_pages(
        self,
        tenant_url,
        headers,
        resource_name,
        **kwargs,
    ):
        pages = kwargs.get("total_pages", 1)
        if kwargs.get("fetch_mode") == "loop" and kwargs.get("loop_pages"):
            # for loop fetch, pages will not be calculated (to avoid time
            # consuming calculations) and it will send as param from the
            # resource, as the amount of batches from the resource to loop over
            pages = kwargs.get("loop_pages")
        start_page = kwargs.get("start_page", 1)
        _logger.info(f".... Starting fetching {pages} pages")
        for index in range(start_page, pages + 1):
            kwargs.update({"page_index": index, "page_number": index})
            self._fetch_single_page(
                tenant_url,
                headers,
                resource_name,
                **kwargs,
            )

    def _create_fetch_error_log(self, error, resource_name):
        """Create error log for fetch error."""
        resource = self.env["weclapp.resource"].search(
            [("resource_name", "=", resource_name)], limit=1
        )
        self.env["weclapp.resource.log"].create(
            {
                "message": f"{error}",
                "resource_id": resource.id,
            }
        )

    def count_resource(
        self, resource_name, loop_resource_name=None, loop_over_ids=None
    ):
        """Count resources in Weclapp.

        For normal count, we can just count the total of records.
        For loop count, we have to loop over the IDs and count the total.

        Args:
            resource_name (str): weclapp resource name. E.g: purchaseOrder
            loop_resource_name (str): weclapp resource name to loop over.
            loop_over_ids (list): list of IDs to loop over.
                Some resources will not return the total
                unless we specify entityId and entityName
                (for example Comments in Helpdesk Tickets). For such
                cases, we have to loop and get to total at the end
        Returns:
            int: total records
        """
        try:
            total = 0
            tenant_url, headers = self._get_credentials()
            count_url = urljoin(tenant_url + "/", f"{resource_name}/count")
            if not loop_over_ids:
                response = requests.get(count_url, headers=headers)
                if response.status_code == 200:
                    response_data = response.json()
                    total = response_data["result"]
                else:
                    response.raise_for_status()
            else:
                loop_total = len(loop_over_ids)
                for index, entity_id in enumerate(loop_over_ids, start=1):
                    _logger.info(f".... Counting in loop {index}/{loop_total}")
                    response = requests.get(
                        f"{count_url}?entityId={entity_id}"
                        + f"&entityName={loop_resource_name}",
                        headers=headers,
                    )
                    if response.status_code == 200:
                        response_data = response.json()
                        total += response_data["result"]
                    else:
                        response.raise_for_status()
            return total
        except Exception as e:
            raise ValidationError(e)

    def download_document_content(self, document_id):
        try:
            tenant_url, headers = self._get_credentials()
            url = urljoin(tenant_url + '/', f"document/id/{document_id}/download")
            response = requests.get(url, headers=headers)
            if response.status_code == 200:
                return response.content
            else:
                response.raise_for_status()
        except Exception as e:
            raise ValidationError(e)
