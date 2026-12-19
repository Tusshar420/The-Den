"""Plain-language use cases for the Claude agents. name -> (group, what it is for, sample prompt).
An agent that is not listed here still shows up: its own description is used and it lands in "Other"."""

GROUPS = ["Den pro team", "Plan and design", "Review my code", "Fix and clean up", "Test and docs", "Security and speed",
          "Python and web", "Other languages", "Business and content", "Open-source release", "AI and automation", "Niche", "Other"]

# Groups whose agents fit The Den (Python, web, general coding) - shown with a "Good for The Den" tag.
RECOMMENDED = {"Den pro team", "Plan and design", "Review my code", "Fix and clean up", "Test and docs", "Security and speed", "Python and web"}

_R = "Review the most recent changes in this project and list any problems, most serious first."
_B = "Check whether this project builds, and if not, explain what is broken and fix it with the smallest change."

CATALOG = {
    # Den pro team (installed by this module from den_team/; Octopus's orchestrator hands work to them)
    "den-atlas": ("Den pro team", "Atlas, project manager: turns a goal into phases, tasks and a clear 'done'.", "Make a phased plan for the next piece of work in this project. Do not change any files."),
    "den-sherlock": ("Den pro team", "Sherlock, auditor: checks what is really built against what was asked for.", "Audit this project against its brief and list each requirement's real status, with evidence."),
    "den-architect": ("Den pro team", "Architect: designs how a feature should be built to fit the existing code.", "Design how a new 'export to PDF' feature would fit into this project. Do not change any files."),
    "den-pixel": ("Den pro team", "Pixel, designer: specifies clear screens and flows for phone and desktop.", "Review the main screen of this project and suggest a clearer layout, with phone and desktop notes."),
    "den-forge": ("Den pro team", "Forge, developer: builds complete features and checks them.", "Explain how you would add a small search box to this project. Do not change any files yet."),
    "den-sentinel": ("Den pro team", "Sentinel, reviewer: independently checks changes for bugs and security issues.", _R),
    "den-scout": ("Den pro team", "Scout, tester: tests a feature against what was agreed and gives PASS / FAIL.", "Run this project's tests and give me a PASS / FAIL report with any failures explained."),
    "den-phoenix": ("Den pro team", "Phoenix, bug fixer: finds the real cause of a bug and makes a small safe fix.", "Explain how you would track down a bug where a page shows a blank screen. Do not change any files."),
    "den-rocket": ("Den pro team", "Rocket, release manager: gets a release ready, never publishes on its own.", "Check whether this project is ready for a release and list what is missing. Do not change any files."),
    "den-memo": ("Den pro team", "Memo, memory: keeps a short record of decisions, conventions and known issues.", "Read this project and propose the first entries for its project memory. Do not change any files yet."),
    "den-pulse": ("Den pro team", "Pulse, reporter: writes honest progress reports from checked facts.", "Write a short progress report on this project for me, based only on what you can verify."),
    # Plan and design
    "planner": ("Plan and design", "Turns a big job into a clear step-by-step plan before any code is written.", "Make a step-by-step plan to add a simple search box to this project. Do not change any files."),
    "architect": ("Plan and design", "Advises on how to structure a system and weighs big technical choices.", "Look at how this project is organised and tell me what I should improve first. Do not change any files."),
    "code-architect": ("Plan and design", "Designs a new feature so it fits the way the existing code already works.", "Design how a new 'export to PDF' feature would fit into this project. Do not change any files."),
    "code-explorer": ("Plan and design", "Explains how an existing feature works by following the code from start to end.", "Explain in simple words how this project starts up and what runs first."),
    "spec-miner": ("Plan and design", "Writes down what the code actually does, as a plain list of rules.", "Write a short list of the main rules this project follows. Do not change any existing files."),
    "a11y-architect": ("Plan and design", "Checks that screens are usable by people with disabilities (accessibility).", "Check the main page of this project for accessibility problems and list them."),
    "seo-specialist": ("Business and content", "Audits a website for search-engine problems and gives a fix list.", "Check this project's pages for search-engine (SEO) problems. Do not change any files."),
    # Review
    "code-reviewer": ("Review my code", "Reads recent changes like a careful teammate and points out problems.", _R),
    "code-simplifier": ("Fix and clean up", "Makes code shorter and clearer without changing what it does.", "Find the most tangled code in the files I changed recently and suggest simpler versions. Do not change any files yet."),
    "commit-reviewer": ("Review my code", "Checks your changes before saving them and writes a clear commit message.", "Look at my uncommitted changes and write a good commit message for them."),
    "comment-analyzer": ("Review my code", "Checks that the notes written in the code are still true.", "Check the code comments in the files I changed recently and list any that are wrong or out of date."),
    "silent-failure-hunter": ("Review my code", "Finds places where errors are hidden instead of shown.", "Find places in this project where an error could be swallowed silently."),
    "type-design-analyzer": ("Review my code", "Reviews how data shapes are defined so mistakes are harder to make.", "Review how the main data types are defined in this project and suggest improvements."),
    "pr-test-analyzer": ("Test and docs", "Checks whether a change has good enough tests.", "Check whether my recent changes have enough tests and tell me what is missing."),
    "security-reviewer": ("Security and speed", "Looks for security holes: leaked keys, unsafe input, weak logins.", "Scan this project for security problems and list them, most serious first. Do not change any files."),
    "performance-optimizer": ("Security and speed", "Finds slow code and suggests faster ways to do the same thing.", "Find the slowest-looking parts of this project and suggest fixes. Do not change any files."),
    "database-reviewer": ("Python and web", "Reviews database queries and table design for speed and safety.", "Review the database code in this project for slow or unsafe queries."),
    # Fix and clean up
    "build-error-resolver": ("Fix and clean up", "Gets a broken build or type errors working again with the smallest change.", _B),
    "refactor-cleaner": ("Fix and clean up", "Removes unused and duplicate code safely.", "Find unused or duplicate code in this project and list what could be removed. Do not delete anything yet."),
    "react-build-resolver": ("Fix and clean up", "Fixes a broken React web app build.", _B),
    "django-build-resolver": ("Fix and clean up", "Fixes Django start-up, install and database-migration errors.", _B),
    "loop-operator": ("AI and automation", "Watches an automatic repeating job and steps in if it gets stuck.", "Explain how you would monitor a repeating job and what signs mean it is stuck."),
    # Test and docs
    "tdd-guide": ("Test and docs", "Makes you write the test first, then the code, so bugs are caught early.", "Guide me through adding a small new feature to this project test-first. Start by proposing the first test."),
    "e2e-runner": ("Test and docs", "Clicks through the real app in a browser to check key journeys still work.", "Suggest the 3 most important user journeys to test in this project's web pages. Do not run anything yet."),
    "doc-updater": ("Test and docs", "Keeps README files and guides up to date with the code.", "Check whether the README of this project still matches the code and list what is out of date."),
    "docs-lookup": ("Test and docs", "Looks up the current official documentation for a library and gives examples.", "Look up how to read a JSON file in Python and show a short example."),
    # Python and web
    "python-reviewer": ("Python and web", "Reviews Python code for style, mistakes, safety and speed.", "Review the Python files I changed recently and list problems."),
    "fastapi-reviewer": ("Python and web", "Reviews FastAPI web services (like The Den's own server).", "Review how the API routes in this project are written and list problems."),
    "django-reviewer": ("Python and web", "Reviews Django web apps for mistakes and security gaps.", _R),
    "typescript-reviewer": ("Python and web", "Reviews TypeScript and JavaScript for mistakes and unsafe code.", _R),
    "react-reviewer": ("Python and web", "Reviews React screens for bugs, slowness and accessibility.", _R),
    "vue-reviewer": ("Python and web", "Reviews Vue.js code for bugs and slowness.", _R),
    "php-reviewer": ("Python and web", "Reviews PHP code (useful for the Hostinger task tracker).", _R),
    # Other languages
    "go-reviewer": ("Other languages", "Reviews Go code.", _R), "go-build-resolver": ("Other languages", "Fixes Go build errors.", _B),
    "rust-reviewer": ("Other languages", "Reviews Rust code.", _R), "rust-build-resolver": ("Other languages", "Fixes Rust build errors.", _B),
    "java-reviewer": ("Other languages", "Reviews Java code (Spring Boot and Quarkus).", _R), "java-build-resolver": ("Other languages", "Fixes Java build errors.", _B),
    "kotlin-reviewer": ("Other languages", "Reviews Kotlin and Android code.", _R), "kotlin-build-resolver": ("Other languages", "Fixes Kotlin build errors.", _B),
    "swift-reviewer": ("Other languages", "Reviews Swift (Apple apps) code.", _R), "swift-build-resolver": ("Other languages", "Fixes Swift and Xcode build errors.", _B),
    "cpp-reviewer": ("Other languages", "Reviews C++ code.", _R), "cpp-build-resolver": ("Other languages", "Fixes C++ build errors.", _B),
    "csharp-reviewer": ("Other languages", "Reviews C# and .NET code.", _R), "fsharp-reviewer": ("Other languages", "Reviews F# code.", _R),
    "ruby-reviewer": ("Other languages", "Reviews Ruby and Rails code.", _R), "flutter-reviewer": ("Other languages", "Reviews Flutter and Dart apps.", _R),
    "dart-build-resolver": ("Other languages", "Fixes Dart and Flutter build errors.", _B), "gdscript-reviewer": ("Other languages", "Reviews Godot game code.", _R),
    "pytorch-build-resolver": ("Other languages", "Fixes PyTorch training crashes.", "Explain the most common reasons a PyTorch training run crashes and how to fix each."),
    "harmonyos-app-resolver": ("Other languages", "Helps with HarmonyOS apps.", _R),
    # Business and content
    "marketing-agent": ("Business and content", "Plans campaigns and writes marketing copy, emails and posts.", "Write a short launch email for The Den, a free tool colleagues can install on Windows or Mac."),
    "chief-of-staff": ("Business and content", "Sorts email and messages by urgency and drafts replies.", "Explain how you would sort my incoming messages into skip, info, meeting and needs-action."),
    # Open-source release
    "opensource-forker": ("Open-source release", "Copies a private project and strips out secrets, ready to publish.", "Explain the steps you would take to safely prepare this project for public release. Do not change any files."),
    "opensource-sanitizer": ("Open-source release", "Double-checks a project has no leaked keys or private details before release.", "Scan this project for leaked keys, emails and private details. Do not change any files."),
    "opensource-packager": ("Open-source release", "Adds the README, licence and setup files a public project needs.", "List the files this project would need to be ready for a public GitHub release. Do not create anything yet."),
    # AI and automation
    "gan-planner": ("AI and automation", "Turns a one-line idea into a full product plan (first of a 3-agent build team).", "Turn this idea into a short product plan: a to-do list for a small team."),
    "gan-generator": ("AI and automation", "Builds the app from the plan and improves it from feedback (second of the team).", "Explain how you build an app from a plan. Do not change any files."),
    "gan-evaluator": ("AI and automation", "Tests the running app in a browser and scores it (third of the team).", "Explain how you would test and score a small web app. Do not run anything."),
    "agent-evaluator": ("AI and automation", "Scores another agent's answer for accuracy, clarity and usefulness.", "Score the last answer in this chat for accuracy, completeness and clarity."),
    "harness-optimizer": ("AI and automation", "Tunes your Claude setup to be more reliable and cheaper.", "Look at my Claude setup and suggest changes that make it cheaper or more reliable. Do not change anything."),
    "conversation-analyzer": ("AI and automation", "Finds repeated mistakes in past chats worth preventing with automatic rules.", "Explain what kinds of repeated mistakes you look for in chat history."),
    "rag-pipeline-reviewer": ("AI and automation", "Reviews AI document-search systems for accuracy.", "Explain what you check when reviewing an AI document-search setup."),
    "mle-reviewer": ("AI and automation", "Reviews machine-learning code for data, training and monitoring problems.", "Explain what you check when reviewing machine-learning code."),
    # Niche
    "healthcare-reviewer": ("Niche", "Reviews medical software for patient safety and privacy rules.", _R),
    "bengali-reviewer": ("Niche", "Checks code that handles Bengali text.", _R),
    "homelab-architect": ("Niche", "Plans a home or small-office network.", "Ask me the questions you need to plan my home network."),
    "network-architect": ("Niche", "Designs networks for several offices.", "Ask me the questions you need to design a network for 2 offices."),
    "network-config-reviewer": ("Niche", "Checks router and switch settings for risks.", "Explain what you check in a router configuration."),
    "network-troubleshooter": ("Niche", "Finds why a network is not connecting, step by step, without changing anything.", "Explain your step-by-step method for finding why a computer cannot reach the internet."),
}
