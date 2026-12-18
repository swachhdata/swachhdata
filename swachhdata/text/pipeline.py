from tqdm.auto import tqdm

from .base import ModuleTextRecast


class Pipeline(ModuleTextRecast):
    """Run several recasts one after another.

    Build one by adding recasts together::

        pipe = CaseRecast() + PunctuationsRecast() + StopWordsRecast()
        pipe.setup_recast(text)

    Each step receives the cleaned text of the step before it. Steps that
    extract items (for example ``HashtagsRecast(process='extract_remove')``)
    keep what they extracted on the step itself (``step.hashtags``).
    A step that does not return text, such as :class:`TokenisationRecast`,
    can only be the last step.
    """

    _name = 'Pipeline'

    def __init__(self, chain=None, verbose=1):
        super().__init__(verbose=verbose)
        self.id_pipeline = None
        self.chain = list(chain) if chain is not None else []

    def recast(self):
        super().recast()

        last = len(self.chain) - 1
        for i, rec in enumerate(self.chain):
            if getattr(rec, '_terminal', False) and i != last:
                raise ValueError(
                    f'{rec._name} does not return text, so it must be the last step of a Pipeline'
                )

        recast_tqdm = tqdm(self.chain, leave=self._verbose_status, disable=self._verbose)
        result = self.data
        for rec in recast_tqdm:
            recast_tqdm.set_postfix({'Pipeline process': f'{rec._name}'})
            saved = rec._verbose_level
            rec._set_verbose(0)
            try:
                output = rec.setup_recast(self.data)
            finally:
                rec._set_verbose(saved)

            if getattr(rec, '_terminal', False):
                result = output
            else:
                self.data = rec.data
                result = self.data

        return result
