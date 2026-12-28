export const INTERPOLATION_RE = /\{!(.+?)\}/g

export const hasInterpolation = (s: string) => /\{!.+?\}/.test(s)

/**
 * Whether a composer line runs in the shell (`!git status`) instead of going to the model. Text after
 * two or more `!` is a message (`!!! that is wrong`): there is no shell history for `!!` to repeat.
 * `is_bang_command` (hermes_cli/bang_shell.py) is the same rule for the classic CLI.
 */
export const isBangCommand = (s: string) => /^\s*!(?!!)|^\s*!!\s*$/.test(s)
