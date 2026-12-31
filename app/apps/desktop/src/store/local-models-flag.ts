import { atom, type ReadableAtom } from 'nanostores'

/** Managed local models are not part of this app: their files come from Hugging Face and GitHub. */
export const $localModelsEnabled: ReadableAtom<boolean> = atom(false)

/** Whether a `llamacpp` ("Local") provider may appear in the model selectors. */
export const localModelsSelectable = (): boolean => false
