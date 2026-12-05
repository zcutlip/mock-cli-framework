import os
from pathlib import Path
from typing import Optional, Union


class AbstractPath(Path):
    @classmethod
    def _setup_file_path(cls,
                         dirname: Union[str, Path],
                         fname: Optional[Union[str, Path]] = None,
                         create: Optional[bool] = False) -> Path:
        if fname:
            outpath = Path(dirname, fname)
        else:
            outpath = Path(dirname)
        if create:
            os.makedirs(dirname, exist_ok=True)
            if fname:
                Path.touch(outpath)
        return outpath


class ActualPath(AbstractPath):
    def __init__(self,
                 dirname: Union[str, Path],
                 fname: Optional[Union[str, Path]] = None,
                 create: Optional[bool] = False):
        """
        Create a fully resolved absolute path object from a path name and optionally a filename.
        Optionally create the full path on the filesystem during initialization.

        Parameters
        ----------
        dirname : Union[str, Path]
            Main directory path. Will be parent of fname if provided
        fname : Union[str, Path], optional
            The name of a file to append to the directory path
        create : Optional[bool], optional
            Create the fully qualified directory path on the filesystem.
            If a filename is provided, the file will be touched on the filesystem, creating an empty file if none exists
        """
        dirname = os.path.expanduser(dirname)
        dirname = os.path.abspath(dirname)
        dirname = os.path.realpath(dirname)
        outpath = self._setup_file_path(dirname, fname=fname, create=create)
        super().__init__(outpath)
