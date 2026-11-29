# -*- coding: utf-8 -*-
"""GDPR inventory — the task side of the bridge.

Two things happen here:

* The inventory lists the tasks linked to it (``task_ids``) — the other
  direction of ``project.task.gdpr_inventory_id``.
* Retention is kept away from tasks that are still open. The inventory's domain
  is given a state clause when it starts covering tasks, and the selection step
  applies that clause again on every run, so an officer who rewrites the domain
  cannot accidentally make an open task eligible.

The bridge never writes ``state`` on a task. It reads it.
"""

import logging

from odoo import api, fields, models

from odoo.addons.project.models.project_task import CLOSED_STATES

_logger = logging.getLogger(__name__)

# Retention only reaches tasks that have finished. The clause lives in the
# inventory's own domain, where an officer can read what will be erased, rather
# than being hidden in the module.
TASK_RESTRICT_DOMAIN = "[('state', 'in', %r)]" % sorted(CLOSED_STATES)

# The domains an untouched inventory can carry.
EMPTY_DOMAINS = (False, '', '[]')


class GdprInventory(models.Model):
    _inherit = 'gdpr.inventory'

    task_ids = fields.One2many(
        comodel_name='project.task',
        inverse_name='gdpr_inventory_id',
        string='Tasks',
        help="Tasks linked to this inventory directly. Sub-tasks are not "
             "pulled in through their parent: a sub-task can describe another "
             "person and is linked on its own.",
    )
    task_count = fields.Integer(
        string='Task Count', compute='_compute_task_count')
    description_classified = fields.Boolean(
        string='Task Description Classified',
        compute='_compute_description_classified',
        store=True,
        help="True when this inventory lists the task description among its "
             "Fields, i.e. when the officer has declared that the free text "
             "holds personal data. The bridge does not decide this; it only "
             "reports when it is unset.",
    )

    @api.depends('task_ids')
    def _compute_task_count(self):
        for inventory in self:
            inventory.task_count = len(inventory.task_ids)

    @api.depends('fields_ids', 'inventory_model')
    def _compute_description_classified(self):
        for inventory in self:
            inventory.description_classified = bool(
                inventory.inventory_model.model == 'project.task'
                and 'description' in inventory.fields_ids.mapped('name'))

    def _get_task_restrict_domain(self):
        """The retention clause for project tasks, keyed on ``state``.

        ``state`` is stored, indexed and limited to a closed set of values, so
        a domain on it can be indexed. ``stage_id.fold`` is a kanban preference
        on ``project.task.type``; basing erasure on how a kanban column happens
        to be configured ties a legal decision to a UI setting.
        """
        self.ensure_one()
        return TASK_RESTRICT_DOMAIN

    def _gdpr_apply_task_restrict_domain(self):
        """Give the inventory the task clause where it has no domain yet.

        Only inventories that cover ``project.task`` are touched, and only
        while their domain is empty. A domain written by an officer is left
        alone — the selection step guards the open tasks instead.
        """
        for inventory in self:
            covers_tasks = (
                inventory.inventory_model.model == 'project.task'
                or bool(inventory.task_ids))
            if covers_tasks and inventory.restrict_domain in EMPTY_DOMAINS:
                inventory.restrict_domain = inventory._get_task_restrict_domain()

    def _get_restrict_objects(self):
        """Keep open tasks out of the restriction selection, every run.

        The domain narrows the selection; this keeps the promise even when the
        domain does not mention state. An open task is not "expired", it is
        unfinished, so it is skipped and the skip is written to the run log.
        """
        self.ensure_one()
        objects = super()._get_restrict_objects()
        if self.inventory_model.model != 'project.task':
            return objects
        open_objects = objects.filtered(
            lambda gdpr_object: gdpr_object.object_id
            and gdpr_object.object_id.state not in CLOSED_STATES)
        if open_objects:
            _logger.info(
                '_get_restrict_objects: inventory %s skipped %s open task(s): %s',
                self.name, len(open_objects),
                open_objects.mapped('object_res_id'))
        return objects - open_objects

    @api.model_create_multi
    def create(self, vals_list):
        """Give a new task inventory the closed-task clause.

        Without it the inventory matches nothing: ``restrict_domain`` defaults
        to ``[]``, and an empty domain selects every task — including the open
        ones the bridge is supposed to keep out. The clause is written once,
        here, and an officer who replaces it keeps their own domain; the guard
        in ``_get_restrict_objects()`` still holds.
        """
        inventories = super().create(vals_list)
        inventories._gdpr_apply_task_restrict_domain()
        return inventories

    def write(self, vals):
        result = super().write(vals)
        if 'inventory_model' in vals or 'restrict_domain' in vals:
            self._gdpr_apply_task_restrict_domain()
        return result

    def action_view_tasks(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'project.action_view_task')
        action['domain'] = [('gdpr_inventory_id', '=', self.id)]
        action['context'] = {'default_gdpr_inventory_id': self.id}
        return action
