from tqdm.auto import tqdm

from ..compose.core import BaseTextDatum
from ..utils.exceptions import (
    IncorrectProcessDataType,
    IncorrectVerboseDataType,
    SetupNotImplementedError
)


class ModuleTextRecast(BaseTextDatum):
    """Common behaviour shared by every recast and by :class:`Pipeline`.

    ``verbose`` controls the tqdm progress bar:

    * ``0``  - no progress bar
    * ``1``  - progress bar, kept on screen when done
    * ``-1`` - progress bar, cleared when done
    """

    _name = 'ModuleTextRecast'

    def __init__(self, process=None, verbose=0):
        super().__init__()
        if process is not None and not isinstance(process, (str, list)):
            raise IncorrectProcessDataType(process)

        if isinstance(verbose, bool) or not isinstance(verbose, int):
            raise IncorrectVerboseDataType(verbose)

        self._setup_check = False
        self._process = process
        self._set_verbose(verbose)
        self.id_base_recast = None

    def _set_verbose(self, verbose):
        self._verbose_level = verbose
        # tqdm(leave=...)
        self._verbose_status = verbose != -1
        # tqdm(disable=...)
        self._verbose = not bool(verbose)

    def _progress(self, iterable, label):
        bar = tqdm(iterable, leave=self._verbose_status, disable=self._verbose)
        bar.set_postfix({f'{self._name} process': label})
        return bar

    def setup(self, text):
        """Change the input text to a list of strings and store it."""
        if hasattr(text, 'id_text_datum'):
            # A TextDatum (or another recast): take its data, not its whole state.
            self.data = text.data
        else:
            self.data = text

        self._setup_check = True

    def recast(self):
        """Perform the recast on the setup text."""
        if not self._setup_check:
            raise SetupNotImplementedError(self._setup_check)

    def setup_recast(self, text):
        """Setup & Recast"""
        self.setup(text)
        return self.recast()

    # ------------------------------------------------------------------ #
    # Pipeline composition
    # ------------------------------------------------------------------ #
    @staticmethod
    def _as_chain(obj):
        if hasattr(obj, 'id_pipeline'):
            return list(obj.chain)
        if hasattr(obj, 'id_base_recast'):
            return [obj]
        raise TypeError(
            f'Only recasts and Pipelines can be combined, got {type(obj).__name__}'
        )

    def __add__(self, other):
        from .pipeline import Pipeline
        return Pipeline(self._as_chain(self) + self._as_chain(other))

    def __sub__(self, other):
        from .pipeline import Pipeline
        if not hasattr(self, 'id_pipeline'):
            raise TypeError('Recasts can only be removed from a Pipeline')
        chain = list(self.chain)
        if other not in chain:
            raise ValueError(f'{other} not found in Pipeline.chain')
        chain.remove(other)
        return Pipeline(chain, verbose=self._verbose_level)


class BaseTextRecast(ModuleTextRecast):
    """Base class for all text recasts.

    Subclasses set:

    * ``_name``             - display name
    * ``_valid_processes``  - allowed ``process`` values (``None`` for no ``process``)
    * ``_process_aliases``  - alternative spellings mapped onto a valid process
    * ``_extract_attr``     - attribute that receives extracted items
    * ``_recast_text(text)``- the per-string transformation

    For processes named ``'extract'`` the transformation returns the extracted
    items, for ``'extract_*'`` processes it returns ``(text, extracted)``.
    """

    _name = 'BaseTextRecast'
    _valid_processes = None
    _process_aliases = {
        'remove_extract': 'extract_remove',
        'replace_extract': 'extract_replace',
    }
    _extract_attr = None

    def __init__(self, process=None, verbose=0):
        super().__init__(process, verbose)
        if self._valid_processes is not None:
            if not isinstance(process, str):
                raise IncorrectProcessDataType(process)
            process = self._process_aliases.get(process, process)
            if process not in self._valid_processes:
                raise ValueError(
                    f'{self._name}: unsupported process {process!r}, '
                    f'expected one of {list(self._valid_processes)}'
                )
            self._process = process

    def _recast_text(self, text):
        raise NotImplementedError

    def _prepare(self):
        """Hook run once before the data is processed (load models etc.)."""

    @property
    def _label(self):
        return self._process if self._process is not None else 'recast'

    def recast(self):
        super().recast()
        self._prepare()

        results = [self._recast_text(text) for text in self._progress(self.data, self._label)]

        process = self._process if isinstance(self._process, str) else ''
        if process == 'extract':
            setattr(self, self._extract_attr, results)
            return results

        if process.startswith('extract_'):
            texts = [text for text, _ in results]
            extracted = [items for _, items in results]
            setattr(self, self._extract_attr, extracted)
            self.data = texts
            return texts, extracted

        self.data = results
        return results
