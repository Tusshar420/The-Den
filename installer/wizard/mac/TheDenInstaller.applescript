-- The Den - Mac setup wizard. Compiled into "The Den Installer.app" by build-mac.sh.
-- Asks where to install, which parts to install, and the sign-in name, password and licence key the owner
-- gave out, then downloads the LATEST The Den from GitHub and installs it (bootstrap.sh -> install.sh).

property appTitle : "The Den"

on run
	try
		runWizard()
	on error errText number errNum
		if errNum is -128 then return -- the person pressed Cancel
		display dialog "Setup hit a problem:" & return & return & errText buttons {"OK"} default button "OK" with icon stop with title appTitle
	end try
end run

on shellQuote(t)
	return quoted form of t
end shellQuote

on runWizard()
	set homeDir to POSIX path of (path to home folder)
	if homeDir ends with "/" then set homeDir to text 1 thru -2 of homeDir
	do shell script "mkdir -p " & shellQuote(homeDir & "/Applications")

	display dialog "Welcome to The Den." & return & return & "This setup downloads the latest version of The Den from GitHub and installs everything it needs. It takes about 5 to 10 minutes and needs an internet connection." & return & return & "You will not need an administrator password." buttons {"Cancel", "Continue"} default button "Continue" with title appTitle & " Setup"

	-- 1. where to install
	set chosenFolder to choose folder with prompt "Where should The Den be installed? (A folder called TheDen is created inside the one you pick.)" default location (POSIX file (homeDir & "/Applications") as alias)
	set baseDir to POSIX path of chosenFolder
	if baseDir ends with "/" then set baseDir to text 1 thru -2 of baseDir
	set prefix to baseDir & "/TheDen"
	set isUpdate to ((do shell script "[ -f " & shellQuote(prefix & "/queue.db") & " ] && echo yes || echo no") is "yes")

	-- 2. which parts
	set optClaude to "Claude Code: the AI engine that does the work (installed only if missing)"
	set optNetwork to "Let other computers on my network connect (only needed for sharing)"
	set optOpen to "Open The Den when setup finishes"
	set picked to choose from list {optClaude, optNetwork, optOpen} with title appTitle & " Setup" with prompt "Choose what to install. The Den itself is always installed." default items {optClaude, optOpen} with multiple selections allowed and empty selection allowed
	if picked is false then error number -128
	set wantClaude to (picked contains optClaude)
	set wantNetwork to (picked contains optNetwork)
	set wantOpen to (picked contains optOpen)

	-- 3. account and licence (an update keeps the existing ones)
	set userName to ""
	set passWord to ""
	set licenseKey to ""
	if not isUpdate then
		repeat
			set userName to text returned of (display dialog "Choose how you will sign in to The Den." & return & return & "Your name for signing in:" default answer "" buttons {"Cancel", "Continue"} default button "Continue" with title appTitle & " Setup")
			if userName is not "" then exit repeat
			display dialog "Please choose a name." buttons {"OK"} default button "OK" with icon caution with title appTitle & " Setup"
		end repeat
		repeat
			set passWord to text returned of (display dialog "Choose a password (8 or more characters):" default answer "" with hidden answer buttons {"Cancel", "Continue"} default button "Continue" with title appTitle & " Setup")
			set again to text returned of (display dialog "Type the password again:" default answer "" with hidden answer buttons {"Cancel", "Continue"} default button "Continue" with title appTitle & " Setup")
			if (length of passWord) < 8 then
				display dialog "The password needs 8 or more characters." buttons {"OK"} default button "OK" with icon caution with title appTitle & " Setup"
			else if passWord is not again then
				display dialog "The two passwords are not the same." buttons {"OK"} default button "OK" with icon caution with title appTitle & " Setup"
			else
				exit repeat
			end if
		end repeat
		repeat
			set rawKey to text returned of (display dialog "Paste the licence key you were given (it starts with DEN1.):" default answer "" buttons {"Cancel", "Continue"} default button "Continue" with title appTitle & " Setup")
			set licenseKey to do shell script "printf %s " & shellQuote(rawKey) & " | tr -d ' \\t\\r\\n'"
			if licenseKey starts with "DEN1." and (length of licenseKey) > 40 then exit repeat
			display dialog "That licence key does not look right. It should start with DEN1. - please copy the whole key again." buttons {"OK"} default button "OK" with icon caution with title appTitle & " Setup"
		end repeat
	end if

	-- 4. summary
	set summary to "Ready to install." & return & return & "Folder: " & prefix & return
	if wantClaude then
		set summary to summary & "Claude Code: yes" & return
	else
		set summary to summary & "Claude Code: no" & return
	end if
	if wantNetwork then
		set summary to summary & "Network sharing: yes" & return
	else
		set summary to summary & "Network sharing: no" & return
	end if
	if isUpdate then
		set summary to summary & return & "The Den is already here, so this updates it. Your tasks, logins and settings are kept."
	else
		set summary to summary & "Sign-in name: " & userName
	end if
	display dialog summary buttons {"Cancel", "Install"} default button "Install" with title appTitle & " Setup"

	-- 5. run the installer in the background and show real progress
	set resDir to POSIX path of (path to resource "bootstrap.sh") & ""
	set scratch to do shell script "mktemp -d /tmp/theden-setup.XXXXXX"
	set statusFile to scratch & "/status.txt"
	set logFile to scratch & "/setup.log"
	set answersFile to scratch & "/answers.sh"
	do shell script "touch " & shellQuote(statusFile) & " && chmod 700 " & shellQuote(scratch)
	set answers to "export DEN_LOGIN_USER=" & shellQuote(userName) & return & "export DEN_LOGIN_PASSWORD=" & shellQuote(passWord) & return
	if licenseKey is not "" then set answers to answers & "export DEN_LICENSE_KEY=" & shellQuote(licenseKey) & return
	do shell script "umask 077; : > " & shellQuote(answersFile)
	set fh to open for access (POSIX file answersFile) with write permission
	write answers to fh as «class utf8»
	close access fh

	set envText to "DEN_ANSWERS=" & shellQuote(answersFile) & " DEN_STATUS_FILE=" & shellQuote(statusFile) & " DEN_PREFIX=" & shellQuote(prefix)
	if not wantClaude then set envText to envText & " DEN_SKIP_CLAUDE=1"
	if wantNetwork then set envText to envText & " DEN_NETWORK=1"
	set pid to do shell script "nohup env " & envText & " /bin/bash " & shellQuote(resDir) & " > " & shellQuote(logFile) & " 2>&1 < /dev/null & echo $!"

	set progress total steps to 8
	set progress completed steps to 0
	set progress description to "Installing The Den"
	set progress additional description to "Starting..."
	set outcome to ""
	set waited to 0
	repeat while waited < 2700
		delay 1
		set waited to waited + 1
		set lastStep to do shell script "grep '^STEP ' " & shellQuote(statusFile) & " | tail -1 || true"
		if lastStep is not "" then
			try
				set n to (character 6 of lastStep) as integer
				set progress completed steps to n + 1
				set progress additional description to "Step " & (text 6 thru -1 of lastStep)
			end try
		end if
		set outcome to do shell script "grep -E '^(DONE|ERROR:)' " & shellQuote(statusFile) & " | tail -1 || true"
		if outcome is not "" then exit repeat
		set alive to do shell script "kill -0 " & pid & " 2>/dev/null && echo yes || echo no"
		if alive is "no" then
			delay 1
			set outcome to do shell script "grep -E '^(DONE|ERROR:)' " & shellQuote(statusFile) & " | tail -1 || true"
			if outcome is "" then set outcome to "ERROR: Setup stopped unexpectedly. The log is at " & logFile
			exit repeat
		end if
	end repeat
	set progress total steps to 0
	set progress description to ""
	set progress additional description to ""
	do shell script "rm -f " & shellQuote(answersFile)

	-- 6. result
	if outcome is "DONE" then
		set licenseLine to do shell script "grep '^LICENSE:' " & shellQuote(statusFile) & " | tail -1 || true"
		set msg to "The Den is installed." & return & return & "Sign in with the name and password you chose."
		if licenseLine starts with "LICENSE: problem" then
			set msg to msg & return & return & "Your licence is not active yet: " & (text 18 thru -1 of licenseLine) & return & return & "The Den must reach the owner's computer once to check the licence. Connect to the same network (or VPN) as the owner, then open The Den: it checks again by itself."
		end if
		display dialog msg buttons {"Done"} default button "Done" with title appTitle & " Setup"
		if wantOpen then open location "http://127.0.0.1:8787/dashboard"
	else
		set why to text 8 thru -1 of outcome
		set btns to {"Close"}
		if why contains "Python" then set btns to {"Open python.org", "Close"}
		set r to button returned of (display dialog "The Den could not be installed." & return & return & why & return & return & "Nothing is broken: you can run this setup again. Log: " & logFile buttons btns default button (last item of btns) with icon stop with title appTitle & " Setup")
		if r is "Open python.org" then open location "https://www.python.org/downloads/macos/"
	end if
end runWizard
