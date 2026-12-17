* rngdetect Stata export: rnormal() streams plus checks of Stata's other random-number functions.
*
* Run in a FRESHLY STARTED Stata 14 or later (section 0 records the first draws of a new session):
*     cd "<the folder holding this file and seeds.txt>"
*     do stata_export.do
* Everything is written to the subfolder rngdetect_out/ (about 600 MB, mostly the .dta parts).
* Built by scripts/make_stata_package.py; read back with `rngdetect stata-check DIR`.
*
* Outputs (all in rngdetect_out/):
*   fresh_session.csv          runiform() before any set seed (Stata's launch seed is 123456789)
*   log.txt                    the session log, with -about- and the Stata version
*   checks.csv                 test,rng,seed,i,value: small draws of runiform, rnormal, runiformint,
*                              rbinomial and friends, drawnorm, sample, bsample, Mata, mt64s
*   rngstate.txt               c(rngstate) after a few set seed calls
*   interleaved_mt64_launch.dta, launch_rnormal_after_1944600.dta   rnormal() from the launch seed
*   rnormal_<rng>_part<p>.dta  rnormal() streams: variable z<k> is seed number k of seeds.txt
*                              (set seed s, then 16,000 draws), for rng mt64 and kiss32
*   seeds.txt                  a copy of the seed list
*
* No -version- statement at the top on purpose: the draws are those of the Stata that runs this.

* ---------------------------------------------------------------- 0. fresh session (must be first)
clear
set more off
capture mkdir rngdetect_out
quietly set obs 20
generate double u = runiform()
tempname fh
file open `fh' using "rngdetect_out/fresh_session.csv", write text replace
file write `fh' "rng_current,i,u" _n
forvalues i = 1/20 {
    file write `fh' "`c(rng_current)',`i'," %24.16e (u[`i']) _n
}
file close `fh'

capture log close _all
log using "rngdetect_out/log.txt", text replace name(rngdetect)
about
display "stata_version=" c(stata_version) " version=" c(version) " rng=" c(rng) " rng_current=" c(rng_current)
display "os=" c(os) " machine_type=" c(machine_type) " byteorder=" c(byteorder)
capture noisily display "edition_real=" c(edition_real)

* ---------------------------------------------------------------- seed list
tempname sf
file open `sf' using "seeds.txt", read text
local nseeds 0
file read `sf' line
while r(eof) == 0 {
    local line = trim(`"`line'"')
    if `"`line'"' != "" {
        local ++nseeds
        local seed`nseeds' `line'
    }
    file read `sf' line
}
file close `sf'
display "`nseeds' seeds read from seeds.txt"
copy "seeds.txt" "rngdetect_out/seeds.txt", replace

* seeds for the small checks
local SPECIAL 0 1 2 3 5 7 10 42 100 123 999 1000 1234 2024 12345 54321 123456 472195 123456789 2147483647
local FEW 0 1 42 123 12345

* ---------------------------------------------------------------- helper: write one variable to checks.csv
capture program drop rngd_dump
program define rngd_dump
    syntax varname, fh(string) test(string) rng(string) seed(string)
    forvalues i = 1/`=_N' {
        file write `fh' "`test',`rng',`seed',`i'," %24.16e (`varlist'[`i']) _n
    }
end

tempname ck
file open `ck' using "rngdetect_out/checks.csv", write text replace
file write `ck' "test,rng,seed,i,value" _n

* ---------------------------------------------------------------- 1. runiform() under each generator
* the first 300 seeds of seeds.txt plus SPECIAL, 50 draws each
local UNIF
forvalues k = 1/300 {
    local UNIF `UNIF' `seed`k''
}
local UNIF : list UNIF | SPECIAL
foreach rng in mt64 kiss32 {
    set rng `rng'
    foreach s of local UNIF {
        clear
        quietly set obs 50
        set seed `s'
        quietly generate double u = runiform()
        rngd_dump u, fh(`ck') test(runiform) rng(`rng') seed(`s')
    }
}
set rng default
display "section 1 done"

* ---------------------------------------------------------------- 2. version 13 (what Stata 13 users got)
version 13: display "under version 13: rng_current=" c(rng_current)
foreach s of local SPECIAL {
    clear
    quietly set obs 50
    version 13: set seed `s'
    version 13: quietly generate double u = uniform()
    rngd_dump u, fh(`ck') test(uniform) rng(v13) seed(`s')
    clear
    quietly set obs 200
    version 13: set seed `s'
    version 13: quietly generate double z = rnormal()
    rngd_dump z, fh(`ck') test(rnormal) rng(v13) seed(`s')
}
display "section 2 done"

* ---------------------------------------------------------------- 3. rnormal(): text copy, (m, s) form,
*                                                                    and how many uniforms each draw uses
foreach rng in mt64 kiss32 {
    set rng `rng'
    foreach s of local SPECIAL {
        clear
        quietly set obs 200
        set seed `s'
        quietly generate double z = rnormal()
        rngd_dump z, fh(`ck') test(rnormal) rng(`rng') seed(`s')
        clear
        quietly set obs 200
        set seed `s'
        quietly generate double z = rnormal(120, 15)
        rngd_dump z, fh(`ck') test(rnormal_120_15) rng(`rng') seed(`s')
    }
    * n draws of rnormal(), then the next 20 runiform(): locates the uniform stream after them
    foreach s of local FEW {
        foreach n in 1 2 3 10 100 1000 {
            clear
            quietly set obs `n'
            set seed `s'
            quietly generate double z = rnormal()
            clear
            quietly set obs 20
            quietly generate double u = runiform()
            rngd_dump u, fh(`ck') test(after_rnormal_`n') rng(`rng') seed(`s')
        }
    }
}
set rng default
display "section 3 done"

* ---------------------------------------------------------------- 3b. rnormal() call by call: after every draw,
*   one runiform(), so each u locates the stream exactly (Mata shares Stata's generator and seed)
foreach rng in mt64 kiss32 {
    set rng `rng'
    foreach s of local FEW {
        set seed `s'
        mata: rngd_Z = J(2000, 2, .)
        mata: for (rngd_i = 1; rngd_i <= 2000; rngd_i++) { rngd_Z[rngd_i, 1] = rnormal(1, 1, 0, 1); rngd_Z[rngd_i, 2] = runiform(1, 1) ; }
        mata: st_matrix("rngd_M", rngd_Z)
        clear
        quietly svmat double rngd_M, names(m)
        rngd_dump m1, fh(`ck') test(interleaved_rnormal) rng(`rng') seed(`s')
        rngd_dump m2, fh(`ck') test(interleaved_runiform) rng(`rng') seed(`s')
    }
}
set rng default
display "section 3b done"

* the same, one million calls from the launch seed, saved as .dta: enough to work out rnormal()'s method
set seed 123456789
mata: rngd_Z = J(1000000, 2, .)
mata: for (rngd_i = 1; rngd_i <= 1000000; rngd_i++) { rngd_Z[rngd_i, 1] = rnormal(1, 1, 0, 1); rngd_Z[rngd_i, 2] = runiform(1, 1) ; }
clear
mata: st_addobs(1000000)
mata: (void) st_addvar("double", ("z", "u"))
mata: st_store(., ("z", "u"), rngd_Z)
quietly save "rngdetect_out/interleaved_mt64_launch.dta", replace
mata: mata drop rngd_Z
display "interleaved_mt64_launch.dta saved"

* a session that never sets the seed: 1,944,600 runiform() draws, then two million rnormal()
clear
quietly set obs 1944600
set seed 123456789
quietly generate double u = runiform()
clear
quietly set obs 2000000
quietly generate double z = rnormal()
quietly save "rngdetect_out/launch_rnormal_after_1944600.dta", replace
display "launch_rnormal_after_1944600.dta saved"

* ---------------------------------------------------------------- 3c. how a uniform on (a,b) is stored, and
*   whether -if- skips draws for the rows it leaves out
foreach s of local FEW {
    clear
    quietly set obs 200
    set seed `s'
    quietly generate double x = runiform(.03, .05)
    rngd_dump x, fh(`ck') test(runiform_ab_double) rng(default) seed(`s')
    clear
    quietly set obs 200
    set seed `s'
    quietly generate x = runiform(.03, .05)
    rngd_dump x, fh(`ck') test(runiform_ab_float) rng(default) seed(`s')
    clear
    quietly set obs 200
    set seed `s'
    quietly generate x = .03 + .02*runiform()
    rngd_dump x, fh(`ck') test(affine_float) rng(default) seed(`s')
    clear
    quietly set obs 200
    set seed `s'
    quietly generate double x = uniform()
    rngd_dump x, fh(`ck') test(uniform_old_name) rng(default) seed(`s')
    clear
    quietly set obs 200
    generate double id = _n
    set seed `s'
    quietly generate double x = runiform() if mod(id, 3) == 0
    rngd_dump x, fh(`ck') test(runiform_if_mod3) rng(default) seed(`s')
    clear
    quietly set obs 200
    generate double id = _n
    set seed `s'
    quietly generate double x = rnormal() if mod(id, 3) == 0
    clear
    quietly set obs 20
    quietly generate double u = runiform()
    rngd_dump u, fh(`ck') test(after_rnormal_if_mod3_200) rng(default) seed(`s')
}
display "section 3c done"

* ---------------------------------------------------------------- 4. runiformint() and other distributions
foreach rng in mt64 kiss32 {
    set rng `rng'
    foreach f in "runiformint(1,6)" "runiformint(0,99)" "runiformint(1,1000000)" ///
            "rbinomial(1,.3)" "rbinomial(10,.5)" "rbinomial(100,.2)" "rbinomial(1000,.01)" ///
            "rpoisson(3)" "rpoisson(50)" "rexponential(1)" "rgamma(2,1)" "rgamma(.5,1)" ///
            "rbeta(2,3)" "rt(5)" "rchi2(3)" "rnbinomial(5,.5)" "rhypergeometric(50,10,5)" ///
            "rlogistic()" "rweibull(2,1)" "rcauchy(0,1)" "rlaplace(0,1)" {
        local tname = subinstr(`"`f'"', ",", ";", .)
        foreach s of local FEW {
            clear
            quietly set obs 200
            set seed `s'
            capture quietly generate double x = `f'
            if _rc {
                display as error "skipped `f' (error " _rc ")"
                continue, break
            }
            rngd_dump x, fh(`ck') test(`tname') rng(`rng') seed(`s')
        }
        * uniforms used: 100 draws, then the next 20 runiform()
        foreach s of local FEW {
            clear
            quietly set obs 100
            set seed `s'
            capture quietly generate double x = `f'
            if _rc continue, break
            clear
            quietly set obs 20
            quietly generate double u = runiform()
            rngd_dump u, fh(`ck') test(after_`tname'_100) rng(`rng') seed(`s')
        }
    }
}
set rng default
display "section 4 done"

* ---------------------------------------------------------------- 5. drawnorm, sample, bsample (default rng)
matrix rngd_C = (1, .5 \ .5, 1)
foreach s of local FEW {
    drawnorm x1, n(200) seed(`s') double clear
    rngd_dump x1, fh(`ck') test(drawnorm_1) rng(default) seed(`s')
    drawnorm x1 x2, n(200) corr(rngd_C) seed(`s') double clear
    rngd_dump x1, fh(`ck') test(drawnorm_2_x1) rng(default) seed(`s')
    rngd_dump x2, fh(`ck') test(drawnorm_2_x2) rng(default) seed(`s')
    clear
    quietly set obs 100
    generate double id = _n
    set seed `s'
    quietly sample 30, count
    rngd_dump id, fh(`ck') test(sample_30_of_100) rng(default) seed(`s')
    clear
    quietly set obs 100
    generate double id = _n
    set seed `s'
    quietly bsample
    rngd_dump id, fh(`ck') test(bsample_100) rng(default) seed(`s')
}
display "section 5 done"

* ---------------------------------------------------------------- 6. Mata matrices (fill order)
foreach s of local FEW {
    set seed `s'
    mata: st_matrix("rngd_M", runiform(10, 3))
    clear
    quietly svmat double rngd_M, names(m)
    foreach c in 1 2 3 {
        rngd_dump m`c', fh(`ck') test(mata_runiform_10x3_col`c') rng(default) seed(`s')
    }
    set seed `s'
    mata: st_matrix("rngd_M", rnormal(10, 3, 0, 1))
    clear
    quietly svmat double rngd_M, names(m)
    foreach c in 1 2 3 {
        rngd_dump m`c', fh(`ck') test(mata_rnormal_10x3_col`c') rng(default) seed(`s')
    }
}
display "section 6 done"

* ---------------------------------------------------------------- 7. mt64s streams (Stata 15 or later)
capture set rng mt64s
if _rc {
    display as error "set rng mt64s not available (Stata 14?): section 7 skipped"
}
else {
    foreach s of local FEW {
        foreach k in 1 2 3 {
            clear
            quietly set obs 50
            set seed `s'
            set rngstream `k'
            quietly generate double u = runiform()
            rngd_dump u, fh(`ck') test(mt64s_seed_then_stream`k') rng(mt64s) seed(`s')
            clear
            quietly set obs 50
            set rngstream `k'
            set seed `s'
            quietly generate double u = runiform()
            rngd_dump u, fh(`ck') test(mt64s_stream`k'_then_seed) rng(mt64s) seed(`s')
        }
    }
    set rng default
}
display "section 7 done"
file close `ck'

* ---------------------------------------------------------------- 8. c(rngstate) after set seed
tempname st
file open `st' using "rngdetect_out/rngstate.txt", write text replace
foreach rng in mt64 kiss32 {
    set rng `rng'
    foreach s in 0 1 12345 123456789 {
        set seed `s'
        file write `st' "`rng' `s' `c(rngstate)'" _n
    }
}
set rng default
file close `st'
display "section 8 done"

* ---------------------------------------------------------------- 9. rnormal() streams (the big part)
local L = 16000
local chunk = 500
foreach rng in mt64 kiss32 {
    set rng `rng'
    local part = 0
    forvalues k0 = 1(`chunk')`nseeds' {
        local ++part
        local k1 = min(`k0' + `chunk' - 1, `nseeds')
        clear
        quietly set obs `L'
        forvalues k = `k0'/`k1' {
            set seed `seed`k''
            quietly generate double z`k' = rnormal()
            label variable z`k' "seed `seed`k''"
        }
        quietly save "rngdetect_out/rnormal_`rng'_part`part'.dta", replace
        display "rnormal `rng' part `part' (seeds `k0' to `k1') saved"
    }
}
set rng default

display "ALL DONE. Please zip the folder rngdetect_out and send it back."
log close rngdetect
