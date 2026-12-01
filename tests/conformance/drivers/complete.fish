# Layer 3 driver: complete.fish SCRIPT < requests > answers
#
# Asks fish itself what it would offer. Each input line is "id<US>command
# line". Each output line is "id<US>value<TAB>description...".

source $argv[1]

while read -l line
    set -l parts (string split -m 1 \x1f -- $line)
    string join \x1f -- $parts[1] (complete -C "$parts[2]")
end

# The status of the last answer is not the status of the driver.
exit 0
