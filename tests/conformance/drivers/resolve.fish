# Layer 2 driver: resolve.fish SCRIPT PREFIX < cases > answers
#
# Each input line is "id<US>incomplete<US>word...". Each output line is
# "id<US>kind<US>value<TAB>help...".

source $argv[1]
set -l resolve $argv[2]_resolve
set -l kind $argv[2]_kind
set -l vals $argv[2]_vals

while read -l line
    set -l parts (string split \x1f -- $line)
    $resolve "$parts[2]" $parts[3..-1]
    string join \x1f -- $parts[1] $$kind $$vals
end

exit 0
