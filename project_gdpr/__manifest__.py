# -*- coding: utf-8 -*-
##############################################################################
#
#    Odoo SA, Open Source Management Solution, third party addon
#    Copyright (C) 2022- Vertel Sverige AB (<https://vertel.se>).
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    along with this program. If not, see <http://www.gnu.org/licenses/>.
#
##############################################################################

{
    'name': 'Project: GDPR Bridge',
    'version': '18.0.1.0.0',
    'summary': 'Links project tasks to the GDPR inventory that covers them.',
    'category': 'Project',
    'description': '''
GDPR Bridge
===========

    Links project tasks to the GDPR inventory that covers them.

    A task is where work about a person is described in the most detail. The
    bridge lets an inventory describe that processing, keeps retention off
    tasks that are still open, and reports the tasks no inventory covers.

    Features:

        - UI Integration: Extends 2 view(s) in the Odoo interface.
        - Extends Odoo: Builds on project.task, gdpr.inventory.
    ''',
    'author': 'Vertel Sverige AB',
    'website': 'https://vertel.se/apps/odoo-project/project_gdpr',
    'license': 'AGPL-3',
    'maintainer': 'Vertel Sverige AB',
    'repository': 'https://github.com/vertelab/odoo-project',
    'depends': [
        'project',
        'gdpr_inventory',
    ],
    'data': [
        'views/project_task_views.xml',
        'views/gdpr_inventory_views.xml',
    ],
    'demo': [],
    'application': False,
    'installable': True,
    'auto_install': False,
}
