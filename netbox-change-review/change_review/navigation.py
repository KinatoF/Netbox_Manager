from netbox.choices import ButtonColorChoices
from netbox.plugins import PluginMenu, PluginMenuButton, PluginMenuItem

change_request_item = PluginMenuItem(
    link='plugins:change_review:changerequest_list',
    link_text='Change Requests',
    permissions=['change_review.view_changerequest'],
    buttons=(
        PluginMenuButton(
            link='plugins:change_review:changerequest_add',
            title='Add',
            icon_class='mdi mdi-plus-thick',
            color=ButtonColorChoices.GREEN,
            permissions=['change_review.add_changerequest'],
        ),
    ),
)

audit_report_item = PluginMenuItem(
    link='plugins:change_review:changerequest_audit',
    link_text='Audit Report',
    permissions=['change_review.view_changerequest'],
)

review_policy_item = PluginMenuItem(
    link='plugins:change_review:reviewpolicy_list',
    link_text='Review Policies',
    permissions=['change_review.view_reviewpolicy'],
    buttons=(
        PluginMenuButton(
            link='plugins:change_review:reviewpolicy_add',
            title='Add',
            icon_class='mdi mdi-plus-thick',
            color=ButtonColorChoices.GREEN,
            permissions=['change_review.add_reviewpolicy'],
        ),
    ),
)

review_policy_rule_item = PluginMenuItem(
    link='plugins:change_review:reviewpolicyrule_list',
    link_text='Policy Rules',
    permissions=['change_review.view_reviewpolicyrule'],
    buttons=(
        PluginMenuButton(
            link='plugins:change_review:reviewpolicyrule_add',
            title='Add',
            icon_class='mdi mdi-plus-thick',
            color=ButtonColorChoices.GREEN,
            permissions=['change_review.add_reviewpolicyrule'],
        ),
    ),
)

menu = PluginMenu(
    label='Change Review',
    groups=(
        ('Requests', (change_request_item, audit_report_item)),
        ('Policies', (review_policy_item, review_policy_rule_item)),
    ),
    icon_class='mdi mdi-source-pull',
)
