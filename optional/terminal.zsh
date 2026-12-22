# Source after setting your Zsh keymap. No desktop or package setup.
typeset -g SYSTEM_TOOLS_ROOT=${${(%):-%x}:A:h:h}

autoload -Uz edit-command-line
zle -N edit-command-line
zstyle ':zle:edit-command-line' editor nvim -u NONE -i NONE -n \
  --cmd 'set nomodeline noundofile nobackup nowritebackup' \
  -c 'nnoremap <buffer> <C-x> <Cmd>wq<CR>' \
  -c 'inoremap <buffer> <C-x> <Cmd>wq<CR>'
bindkey '^x' edit-command-line
bindkey -M vicmd '^x' edit-command-line

clips() {
  local dir=${CLIPBOARD_STACK_DIR:-$SYSTEM_TOOLS_ROOT/bin}
  if [[ -z ${CLIPBOARD_STACK_DIR:-} && ! -x $dir/clipboard-stack ]]; then
    dir=$HOME/.local/bin
  fi
  [[ -x $dir/clipboard-stack && -r $dir/clipboard-ui.lua ]] || return 1
  command nvim -u NONE -i NONE -n --noplugin -S "$dir/clipboard-ui.lua"
}

scrollback() {
  emulate -L zsh
  setopt pipefail
  if [[ $# == 1 && $1 == --tmux ]] || [[ $# == 0 && -t 0 && -n $TMUX ]]; then
    if [[ -z $TMUX || $TMUX_PANE != %<-> ]]; then
      print -u2 'Run inside the tmux pane you want to read.'
      return 1
    fi
    command tmux capture-pane -p -S - -t "$TMUX_PANE" | scrollback
  elif [[ $# == 0 && ! -t 0 ]]; then
    command nvim -u NONE -i NONE -n -R --cmd 'set nomodeline noundofile' \
      -c 'setlocal buftype=nofile bufhidden=wipe nomodifiable nowrap' \
      -c 'set clipboard=unnamedplus' -c 'normal! G' -
  else
    print -u2 'Use: command | scrollback, or scrollback inside tmux.'
    return 2
  fi
}
