"""Row striping for multi-row tables/lists.

gave every multi-row Treeview/list two alternating
zebra backgrounds; /41 added the vivid 5-colour rotation
on two money lists. (user, explicit instruction
): EVERY table's rows must rotate vivid colours, each
row different from the row before and after it. These two helpers
therefore DELEGATE to src.ui.vivid_rows, so every existing call
site (all at the END of a fill routine) picks up the rotation
with no per-site change.

Meaning FOREGROUNDS are preserved: ttk tag precedence follows
tag CREATION order (first-configured tag wins a conflicting
option -- probed on DISPLAY:98, ), and every meaning
tag in the app (patient name colours, the red "debt" tag,
appointment attendance statuses) is configured BEFORE the first
striping call on its tree; the vivid tags set the background and
a dark foreground that those earlier tags still override.
<200 lines."""
from src.ui.vivid_rows import vivid_listbox, vivid_tree


def zebra_tree(tree):
    """vivid rotation over the tree's rows (was zebra)."""
    vivid_tree(tree)


def zebra_listbox(lb):
    """vivid rotation in a tk.Listbox (a RoundedListbox
    wrapper is unwrapped to its inner Listbox first)."""
    vivid_listbox(lb)
