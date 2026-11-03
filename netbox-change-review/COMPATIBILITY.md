# Compatibility Matrix

| Release | Minimum NetBox Version | Maximum NetBox Version | Requires netbox-branching |
|---------|-------------------------|-------------------------|----------------------------|
| 0.1.1   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.0   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |

0.1.0 built wheels/sdists without the plugin's `templates/` directory (setuptools
only auto-discovers `.py` files), which worked fine with `pip install -e .` but
raised `TemplateDoesNotExist` after a real (non-editable) wheel install. Fixed in
0.1.1 - upgrade if you installed 0.1.0 from a built package rather than `-e`.
