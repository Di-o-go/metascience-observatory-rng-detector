Stata random-number export for rngdetect
========================================

Thank you for running this! It needs Stata 14 or later (any edition) and about 10 minutes.
It only generates random numbers and writes files into a new subfolder; it does not read or
change anything else on your computer.

1. Unzip this folder somewhere (it holds stata_export.do, seeds.txt and this README).
2. Start Stata fresh (quit and reopen it if it is already open: the script records the first
   random numbers of a new session, so nothing should run before it).
3. In the Stata command window, type (with your own path):

       cd "C:/path/to/rngdetect_stata"
       do stata_export.do

4. Wait for "ALL DONE" in the results window. A subfolder rngdetect_out/ now holds about
   600 MB of files (mostly rnormal_*_part*.dta).
5. Zip rngdetect_out/ and upload it with the Dropbox upload link Dan sent you (or any file
   sharing you prefer; it is too big for email).

If it stops with an error, please send rngdetect_out/log.txt (small enough to email) and a
screenshot of the error. Which Stata version you have is recorded in log.txt automatically.

What it does: for a list of seeds it runs `set seed` and records the numbers Stata's random
functions (runiform, rnormal, runiformint, rbinomial, drawnorm, ...) produce, so that our
open-source detector can recognise numbers made this way in published data.
