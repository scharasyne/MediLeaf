"""MediLeaf CLI and shared corpus utilities."""

from pathlib import Path

# Keep medileaf.screen, medileaf.extract and medileaf.passages importable
# from both a source checkout and the step packages installed by setuptools.
_package = Path(__file__).resolve().parent
for _installed, _source in (
    ("selection", "01_selection/scripts"),
    ("extraction", "02_extraction/scripts"),
    ("engine", "03_passages/scripts/engine"),
):
    _directory = _package / _installed
    if not _directory.is_dir():
        _directory = _package.parents[1] / "preprocessing" / _source
    __path__.append(str(_directory))
