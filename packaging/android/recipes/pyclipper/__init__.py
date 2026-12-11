"""pyclipper (Clipper, a C++ polygon clipper, through Cython): what makes 路徑運算 quick (kiasecut/pathops.py). Built
from its source release like kiwisolver's recipe in python-for-android. Without it the app still runs: pathops falls
back to Qt's boolean operations (slow on paths that cross themselves a lot)."""
from pythonforandroid.recipe import PyProjectRecipe


class PyclipperRecipe(PyProjectRecipe):
    site_packages_name = "pyclipper"
    version = "1.4.0"
    url = "https://files.pythonhosted.org/packages/source/p/pyclipper/pyclipper-{version}.tar.gz"
    need_stl_shared = True
    hostpython_prerequisites = ["Cython>=3", "setuptools_scm>=8"]

    def get_recipe_env(self, arch, **kwargs):
        env = super().get_recipe_env(arch, **kwargs)
        flags = " -I" + self.ctx.python_recipe.include_root(arch.arch)
        env["CFLAGS"] += flags
        env["CPPFLAGS"] += flags
        env["LDFLAGS"] += " -shared"
        env["SETUPTOOLS_SCM_PRETEND_VERSION"] = self.version
        return env


recipe = PyclipperRecipe()
