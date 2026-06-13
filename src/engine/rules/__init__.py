# src/engine/rules/__init__.py

import pkgutil
import importlib

# --- Register all rule modules in the 'rules' directory ---
# This ensures that any new rule file added to this folder
# will be automatically discovered and registered, as long as it uses the
# RULE_REGISTRY.register("...") call at the module level.

# Path to the rules package
package_path = __path__
package_name = __name__

for _, module_name, _ in pkgutil.walk_packages(package_path, package_name + '.'):
    # Import the module to trigger the registration
    importlib.import_module(module_name)
