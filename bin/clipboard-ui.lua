-- Virtual history only: no filenames, plugins or temporary clipboard files.
local api = vim.api
local backend = vim.fs.dirname(debug.getinfo(1, "S").source:sub(2)) .. "/clipboard-stack"
vim.bo.buftype = "nofile"
vim.bo.bufhidden = "wipe"
vim.bo.swapfile = false
vim.bo.modeline = false
vim.bo.undolevels = -1
vim.bo.modifiable = false
vim.wo.wrap = false
vim.wo.cursorline = true
vim.wo.number = true
vim.o.ignorecase = true
vim.o.smartcase = true
vim.o.laststatus = 2
vim.wo.winbar = " Clipboard    Enter copy   dd delete   / search   q quit"

local items = {}
local function run(action)
  local line = vim.fn.line(".")
  local selected = items[line]
  local args = { backend, "ui", action }
  if action == "clear" then
    local newest = 0
    for _, item in ipairs(items) do
      if not item.pinned then newest = math.max(newest, item.id) end
    end
    if newest == 0 or vim.fn.input("Clear unpinned history? Type yes: ") ~= "yes" then return end
    table.insert(args, tostring(newest))
  elseif action == "delete" or action == "copy" or action == "pin" or action == "unpin" then
    if not selected then return end
    table.insert(args, tostring(selected.id))
  end
  local result = vim.system(args):wait()
  if result.code ~= 0 then
    vim.notify(result.stderr, vim.log.levels.ERROR)
    return
  end
  if action == "copy" then vim.cmd.quit(); return end
  local state = vim.json.decode(result.stdout)
  items = state.items
  local lines = {}
  for i, item in ipairs(items) do
    lines[i] = (item.pinned and "* " or "  ") .. item.label
    if selected and selected.id == item.id then line = i end
  end
  if #lines == 0 then lines[1] = "  History is empty" end
  vim.bo.modifiable = true
  api.nvim_buf_set_lines(0, 0, -1, false, lines)
  vim.bo.modifiable = false
  api.nvim_win_set_cursor(0, { math.min(line, #lines), 0 })
  vim.wo.statusline = (state.paused and " PAUSED  :resume" or " Recording  :pause")
    .. "   :pin  :unpin  :clear  :refresh %= %l/%L "
end

for _, action in ipairs({ "pin", "unpin", "pause", "resume", "clear", "refresh" }) do
  local name = "Clip" .. action
  api.nvim_buf_create_user_command(0, name, function()
    run(action == "refresh" and "list" or action)
  end, {})
  vim.cmd(("cnoreabbrev <buffer> <expr> %s getcmdtype() == ':' && getcmdline() == '%s' ? '%s' : '%s'")
    :format(action, action, name, action))
end
vim.keymap.set("n", "dd", function() run("delete") end, { buffer = true })
vim.keymap.set("n", "<CR>", function() run("copy") end, { buffer = true })
vim.keymap.set("n", "q", "<Cmd>quit<CR>", { buffer = true })
for _, key in ipairs({ "gf", "gF", "<C-w>f", "<C-w>F", "gx" }) do
  vim.keymap.set("n", key, "<Nop>", { buffer = true })
end
run("list")
