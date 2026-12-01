# cliha runtime for fish. Implements spec/behaviour.md over the tables written
# by the emitter. "_cliha_PROG" is replaced with a per-program prefix.
#
# Only builtins are used, so nothing below starts a process, except
# _cliha_PROG_defer, which asks the application itself through Click's
# completion protocol.

# _cliha_PROG_resolve INCOMPLETE [WORD...]
#
# Sets _cliha_PROG_kind to cand, files, dirs, defer or none, _cliha_PROG_vals
# to the candidates ("value" or "value<TAB>help"), _cliha_PROG_inc to the part
# of INCOMPLETE that is being completed and _cliha_PROG_vpre to what precedes it.
function _cliha_PROG_resolve
    set -l inc "$argv[1]"
    set -l words $argv[2..-1]
    set -l tail $words
    set -l n (count $words)
    set -l i 0
    set -l node 1
    set -l seen
    set -l pos 0
    set -l raw 0
    set -l k

    set -g _cliha_PROG_kind none
    set -g _cliha_PROG_vals
    set -g _cliha_PROG_vpre ''
    set -g _cliha_PROG_inc "$inc"

    # R1
    if string match -q '*x*' -- "$_cliha_PROG_nf[1]"
        set _cliha_PROG_kind defer
        return 0
    end

    # The walk: R2-R10.
    while test $i -lt $n
        set i (math $i + 1)
        set -l w $words[$i]

        if test $raw -eq 0
            # R2
            if test "$w" = --
                set raw 1
                continue
            end

            # A regex: "?" is not a wildcard in every version of fish.
            if string match -q -r -- '^-.' "$w"
                set -l parts (string split -m 1 = -- "$w")
                set -l arity ''
                set k (contains -i -- "$node $parts[1]" $_cliha_PROG_ok)
                and set arity $_cliha_PROG_oa[$k]

                if set -q parts[2]
                    # R5
                    if test "$arity" = v; and test $_cliha_PROG_ow[$k] -eq 1; and test (string length -- "$parts[1]") -gt 2
                        set -a seen $_cliha_PROG_oq[$k]
                        continue
                    end
                    # R6
                    set _cliha_PROG_kind defer
                    return 0
                end

                switch "$arity"
                    case f
                        # R3
                        set -a seen $_cliha_PROG_oq[$k]
                        continue
                    case v
                        # R4
                        if test (math $n - $i) -lt $_cliha_PROG_ow[$k]
                            break
                        end
                        set i (math $i + $_cliha_PROG_ow[$k])
                        set -a seen $_cliha_PROG_oq[$k]
                        continue
                    case '*'
                        # R6
                        set _cliha_PROG_kind defer
                        return 0
                end
            end
        end

        if string match -q '*g*' -- "$_cliha_PROG_nf[$node]"
            if not set k (contains -i -- "$node $w" $_cliha_PROG_sk)
                # R9
                if string match -q '*d*' -- "$_cliha_PROG_nf[$node]"
                    set _cliha_PROG_kind defer
                    return 0
                end
                # R8
                break
            end
            set -l child $_cliha_PROG_sv[$k]
            # R1
            if string match -q '*x*' -- "$_cliha_PROG_nf[$child]"
                set _cliha_PROG_kind defer
                return 0
            end
            # R7
            set node $child
            set seen
            set pos 0
            set raw 0
        else
            # R10
            set pos (math $pos + 1)
        end
    end

    # R11
    if test "$inc" = =
        set inc ''
    else if string match -q -- '-*=*' "$inc"
        set -l parts (string split -m 1 = -- "$inc")
        set -a tail $parts[1]
        set inc "$parts[2]"
        set _cliha_PROG_vpre "$parts[1]="
    end
    set _cliha_PROG_inc "$inc"

    set -l option_like 0
    string match -q -- '-*' "$inc"
    and set option_like 1
    set -l prefix '^'
    test -n "$inc"
    and set prefix '^'(string escape --style=regex -- "$inc")
    set -l target

    # R12
    if test $option_like -eq 0; or contains -- -- $tail
        # R13, R14
        set -l t (count $tail)
        set -l maxn $_cliha_PROG_nm[$node]
        test $maxn -gt $t
        and set maxn $t
        set -l d 0
        set -l nearest 0
        set -l reach
        set -l reachn 0
        while test $d -lt $maxn
            set -l w $tail[(math $t - $d)]
            if string match -q -- '-*' "$w"
                set -l nargs 0
                set -l p
                if set k (contains -i -- "$node $w" $_cliha_PROG_ok)
                    switch $_cliha_PROG_oa[$k]
                        case i
                            set _cliha_PROG_kind defer
                            return 0
                        case v
                            set nargs $_cliha_PROG_ow[$k]
                            set p $_cliha_PROG_oq[$k]
                    end
                end
                if test $nearest -eq 0
                    set nearest 1
                    if test $nargs -gt $d
                        set reach $p
                        set reachn $nargs
                    end
                else if test $nargs -gt $d
                    set _cliha_PROG_kind defer
                    return 0
                else if set -q reach[1]; and test $d -lt $reachn
                    set _cliha_PROG_kind defer
                    return 0
                end
            end
            set d (math $d + 1)
        end
        set target $reach

        # R15, R16
        if not set -q target[1]; and not string match -q '*g*' -- "$_cliha_PROG_nf[$node]"
            set -l total 0
            set -l j $_cliha_PROG_as[$node]
            set -l last $_cliha_PROG_as[(math $node + 1)]
            while test $j -lt $last
                set -l nargs $_cliha_PROG_an[$j]
                if test $nargs -lt 0
                    set target $_cliha_PROG_ap[$j]
                    break
                end
                if test $pos -lt (math $total + $nargs)
                    if test $nargs -gt 1; and test $pos -gt $total
                        set _cliha_PROG_kind defer
                        return 0
                    end
                    set target $_cliha_PROG_ap[$j]
                    break
                end
                set total (math $total + $nargs)
                set j (math $j + 1)
            end
        end
    end

    # R20-R25
    if set -q target[1]
        switch $_cliha_PROG_pf[$target]
            case f
                set _cliha_PROG_kind files
            case d
                set _cliha_PROG_kind dirs
            case x
                set _cliha_PROG_kind defer
            case c ci
                set -l first $_cliha_PROG_vs[$target]
                set -l last (math $_cliha_PROG_vs[(math $target + 1)] - 1)
                if test $first -le $last
                    if test $_cliha_PROG_pf[$target] = ci
                        # R21
                        if string match -q -r '[^\x00-\x7f]' -- "$inc"
                            set _cliha_PROG_kind defer
                            return 0
                        end
                        set _cliha_PROG_vals (string match -e -r -i -- $prefix $_cliha_PROG_vv[$first..$last])
                    else
                        set _cliha_PROG_vals (string match -e -r -- $prefix $_cliha_PROG_vv[$first..$last])
                    end
                end
        end
        set -q _cliha_PROG_vals[1]
        and set _cliha_PROG_kind cand
        return 0
    end

    # R18
    if test $option_like -eq 0; and string match -q '*d*' -- "$_cliha_PROG_nf[$node]"
        set _cliha_PROG_kind defer
        return 0
    end

    # R17
    set -l first $_cliha_PROG_cs[$node]
    set -l last (math $_cliha_PROG_cs[(math $node + 1)] - 1)
    if test $first -le $last
        set _cliha_PROG_vals (string match -e -r -- $prefix $_cliha_PROG_cl[$first..$last])
    end

    # R19
    if test $option_like -eq 1
        set first $_cliha_PROG_os[$node]
        set last (math $_cliha_PROG_os[(math $node + 1)] - 1)
        if test $first -le $last
            if set -q seen[1]
                set -l j $first
                while test $j -le $last
                    if not contains -- $_cliha_PROG_op[$j] $seen
                        set -a _cliha_PROG_vals (string match -e -r -- $prefix $_cliha_PROG_ol[$j])
                    end
                    set j (math $j + 1)
                end
            else
                set -a _cliha_PROG_vals (string match -e -r -- $prefix $_cliha_PROG_ol[$first..$last])
            end
        end
    end

    set -q _cliha_PROG_vals[1]
    and set _cliha_PROG_kind cand
    return 0
end

# Ask the application. Click has used two reply formats in fish: one
# "type,value<TAB>help" line per item, and three lines per item.
function _cliha_PROG_defer
    set -l cmd $_cliha_PROG_cmd
    test -n "$cmd"
    or set cmd $_cliha_PROG_name
    set -l line (commandline -cp)
    set -l token (commandline -t)
    set -l response (env $_cliha_PROG_var=fish_complete COMP_WORDS="$line" COMP_CWORD="$token" $cmd)

    if contains -- "$response[1]" plain file dir
        set -l i 1
        set -l n (count $response)
        while test $i -le $n
            set -l value (math $i + 1)
            set -l help (math $i + 2)
            _cliha_PROG_reply $response[$i] "$response[$value]" "$response[$help]"
            set i (math $i + 3)
        end
    else
        for item in $response
            set -l fields (string split -m 1 , -- $item)
            set -l parts (string split -m 1 \t -- "$fields[2]")
            _cliha_PROG_reply $fields[1] "$parts[1]" "$parts[2]"
        end
    end
end

# _cliha_PROG_reply TYPE VALUE HELP
function _cliha_PROG_reply
    switch $argv[1]
        case dir
            __fish_complete_directories $argv[2]
        case file
            __fish_complete_path $argv[2]
        case plain
            if test -n "$argv[3]"; and test "$argv[3]" != _
                printf '%s\t%s\n' $argv[2] $argv[3]
            else
                printf '%s\n' $argv[2]
            end
    end
end

# The completion function registered with fish.
function _cliha_PROG_complete
    set -l line (commandline -cp)
    set -l inc (commandline -t)

    # G2
    if test (count $line) -ne 1; or string match -q -r '[\'"\\\\]' -- $line "$inc"
        _cliha_PROG_defer
        return
    end

    # G1
    set -l words (string match -r -a '[^ \t\r\n]+' -- $line)
    set -e words[1]
    if test -n "$inc"; and set -q words[1]; and test "$words[-1]" = "$inc"
        set -e words[-1]
    end
    _cliha_PROG_resolve "$inc" $words

    # G3: a value typed as "--name=value" keeps "--name=" in front.
    switch $_cliha_PROG_kind
        case cand
            printf '%s\n' $_cliha_PROG_vpre$_cliha_PROG_vals
        case files
            set -l paths (__fish_complete_path "$_cliha_PROG_inc")
            set -q paths[1]
            and printf '%s\n' $_cliha_PROG_vpre$paths
        case dirs
            set -l paths (__fish_complete_directories "$_cliha_PROG_inc")
            set -q paths[1]
            and printf '%s\n' $_cliha_PROG_vpre$paths
        case defer
            _cliha_PROG_defer
    end
end
