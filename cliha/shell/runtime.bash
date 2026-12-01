# shellcheck shell=bash
# shellcheck disable=SC2034,SC2154
#
# cliha runtime for bash 4.4+. Implements spec/behaviour.md over the tables
# written by the emitter. "_cliha_PROG" is replaced with a per-program prefix.
#
# Nothing below starts a process, except _cliha_PROG_defer, which asks the
# application itself through Click's completion protocol.

# _cliha_PROG_resolve INCOMPLETE [WORD...]
#
# Sets _cliha_PROG_kind to cand, files, dirs, defer or none, and
# _cliha_PROG_vals to the candidates.
_cliha_PROG_resolve() {
    local inc=$1
    shift
    local -a words=("$@") tail=("$@")
    local n=$# i=0 node=1 seen=' ' pos=0 raw=0
    local w name e p nargs child j end key

    _cliha_PROG_kind=none
    _cliha_PROG_vals=()

    # R1
    if [[ ${_cliha_PROG_nf[1]} == *x* ]]; then
        _cliha_PROG_kind=defer
        return 0
    fi

    # The walk: R2-R10.
    while ((i < n)); do
        w=${words[i]}
        ((i += 1))

        if ((!raw)); then
            # R2
            if [[ $w == -- ]]; then
                raw=1
                continue
            fi

            if [[ $w == -?* ]]; then
                name=${w%%=*}
                e=${_cliha_PROG_opt["$node $name"]-}

                if [[ $w == *=* ]]; then
                    # R5
                    if [[ $e == v*:1 && ${#name} -gt 2 ]]; then
                        p=${e#v}
                        seen+="${p%:*} "
                        continue
                    fi
                    # R6
                    _cliha_PROG_kind=defer
                    return 0
                fi

                case $e in
                    f*)
                        # R3
                        seen+="${e#f} "
                        continue
                        ;;
                    v*)
                        # R4
                        p=${e#v}
                        nargs=${p#*:}
                        if ((n - i < nargs)); then
                            break
                        fi
                        ((i += nargs))
                        seen+="${p%:*} "
                        continue
                        ;;
                    *)
                        # R6
                        _cliha_PROG_kind=defer
                        return 0
                        ;;
                esac
            fi
        fi

        if [[ ${_cliha_PROG_nf[node]} == *g* ]]; then
            child=${_cliha_PROG_sub["$node $w"]-}
            if [[ -z $child ]]; then
                # R9
                if [[ ${_cliha_PROG_nf[node]} == *d* ]]; then
                    _cliha_PROG_kind=defer
                    return 0
                fi
                # R8
                break
            fi
            # R1
            if [[ ${_cliha_PROG_nf[child]} == *x* ]]; then
                _cliha_PROG_kind=defer
                return 0
            fi
            # R7
            node=$child seen=' ' pos=0 raw=0
        else
            # R10
            ((pos += 1))
        fi
    done

    # R11
    if [[ $inc == '=' ]]; then
        inc=
    elif [[ $inc == -*=* ]]; then
        tail+=("${inc%%=*}")
        inc=${inc#*=}
    fi

    local target='' ddash=0
    for w in "${tail[@]}"; do
        if [[ $w == -- ]]; then
            ddash=1
            break
        fi
    done

    # R12
    if ((ddash)) || [[ $inc != -* ]]; then
        # R13, R14
        local t=${#tail[@]} maxn=${_cliha_PROG_nm[node]} d=0 nearest=0 reach='' reachn=0
        if ((maxn > t)); then
            maxn=$t
        fi
        while ((d < maxn)); do
            w=${tail[t - 1 - d]}
            if [[ $w == -* ]]; then
                e=${_cliha_PROG_opt["$node $w"]-}
                nargs=0 p=''
                case $e in
                    i)
                        _cliha_PROG_kind=defer
                        return 0
                        ;;
                    v*)
                        p=${e#v}
                        nargs=${p#*:}
                        p=${p%:*}
                        ;;
                esac
                if ((!nearest)); then
                    nearest=1
                    if ((nargs > d)); then
                        reach=$p reachn=$nargs
                    fi
                elif ((nargs > d)) || { [[ -n $reach ]] && ((d < reachn)); }; then
                    _cliha_PROG_kind=defer
                    return 0
                fi
            fi
            ((d += 1))
        done
        target=$reach

        # R15, R16
        if [[ -z $target && ${_cliha_PROG_nf[node]} != *g* ]]; then
            local total=0
            j=${_cliha_PROG_as[node]} end=${_cliha_PROG_as[node + 1]}
            while ((j < end)); do
                nargs=${_cliha_PROG_an[j]}
                if ((nargs < 0)); then
                    target=${_cliha_PROG_ap[j]}
                    break
                fi
                if ((pos < total + nargs)); then
                    if ((nargs > 1 && pos > total)); then
                        _cliha_PROG_kind=defer
                        return 0
                    fi
                    target=${_cliha_PROG_ap[j]}
                    break
                fi
                ((total += nargs, j += 1))
            done
        fi
    fi

    # R20-R25
    if [[ -n $target ]]; then
        case ${_cliha_PROG_pf[target]} in
            f) _cliha_PROG_kind=files ;;
            d) _cliha_PROG_kind=dirs ;;
            x) _cliha_PROG_kind=defer ;;
            c*)
                key=$inc
                if [[ ${_cliha_PROG_pf[target]} == ci ]]; then
                    # R21
                    if [[ $inc == *[![:ascii:]]* ]]; then
                        _cliha_PROG_kind=defer
                        return 0
                    fi
                    _cliha_PROG_lower "$inc"
                    key=$_cliha_PROG_low
                fi
                j=${_cliha_PROG_vs[target]} end=${_cliha_PROG_vs[target + 1]}
                while ((j < end)); do
                    if [[ ${_cliha_PROG_vk[j]} == "$key"* ]]; then
                        _cliha_PROG_vals+=("${_cliha_PROG_vv[j]}")
                    fi
                    ((j += 1))
                done
                ;;
        esac
        if ((${#_cliha_PROG_vals[@]})); then
            _cliha_PROG_kind=cand
        fi
        return 0
    fi

    # R18
    if [[ ${_cliha_PROG_nf[node]} == *d* && $inc != -* ]]; then
        _cliha_PROG_kind=defer
        return 0
    fi

    # R17
    j=${_cliha_PROG_cs[node]} end=${_cliha_PROG_cs[node + 1]}
    while ((j < end)); do
        if [[ ${_cliha_PROG_cn[j]} == "$inc"* ]]; then
            _cliha_PROG_vals+=("${_cliha_PROG_cn[j]}")
        fi
        ((j += 1))
    done

    # R19
    if [[ $inc == -* ]]; then
        j=${_cliha_PROG_os[node]} end=${_cliha_PROG_os[node + 1]}
        while ((j < end)); do
            if [[ ${_cliha_PROG_on[j]} == "$inc"* && $seen != *" ${_cliha_PROG_op[j]} "* ]]; then
                _cliha_PROG_vals+=("${_cliha_PROG_on[j]}")
            fi
            ((j += 1))
        done
    fi

    if ((${#_cliha_PROG_vals[@]})); then
        _cliha_PROG_kind=cand
    fi
    return 0
}

# Lowercase ASCII the way Python does, whatever the locale of the session.
_cliha_PROG_lower() {
    local LC_ALL=C
    _cliha_PROG_low=${1,,}
}

# Ask the application, as Click's own completion script does.
_cliha_PROG_defer() {
    local IFS=$'\n'
    local line type value

    while IFS= read -r line; do
        IFS=',' read -r type value <<<"$line"
        case $type in
            dir)
                COMPREPLY=()
                compopt -o dirnames
                ;;
            file)
                COMPREPLY=()
                compopt -o default
                ;;
            plain)
                COMPREPLY+=("$value")
                ;;
        esac
    done < <(env COMP_WORDS="${COMP_WORDS[*]}" COMP_CWORD="$COMP_CWORD" \
        "$_cliha_PROG_var=bash_complete" "${_cliha_PROG_cmd:-$1}")
    return 0
}

# The completion function registered with bash.
_cliha_PROG_complete() {
    local -a w=()
    local x

    COMPREPLY=()
    if ((COMP_CWORD < 1)); then
        return 0
    fi

    # G2
    if [[ "${COMP_WORDS[*]}" == *[\'\"\\]* ]]; then
        _cliha_PROG_defer "$1"
        return 0
    fi

    # G1
    for x in "${COMP_WORDS[@]}"; do
        if [[ -n $x ]]; then
            w+=("$x")
        fi
    done
    _cliha_PROG_resolve "${w[COMP_CWORD]-}" "${w[@]:1:COMP_CWORD-1}"

    case $_cliha_PROG_kind in
        cand) COMPREPLY=("${_cliha_PROG_vals[@]}") ;;
        files) compopt -o default ;;
        dirs) compopt -o dirnames ;;
        defer) _cliha_PROG_defer "$1" ;;
    esac
    return 0
}
