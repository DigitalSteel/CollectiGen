# Windows prerequisite

CollectiGen's public portable package does not redistribute Microsoft Visual C++
runtime DLLs. It uses the official system-wide **Microsoft Visual C++ v14
Redistributable (x64)**, version 14.44.35211.0 or newer.

The launcher checks this prerequisite before Python starts. When it is missing or
outdated, ordinary installation or repair does not begin and no application or user
data is changed.

## Online setup

Use Microsoft's current official instructions and x64 download:

<https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170>

Rerun `Start_CollectiGen.bat` after the Microsoft installer completes. CollectiGen
does not download or silently install this system prerequisite.

## Offline setup

1. On a connected computer, obtain `vc_redist.x64.exe` from the official Microsoft
   page above.
2. Copy it to `Prerequisites\vc_redist.x64.exe` beside the CollectiGen launcher, or
   choose another local path when running
   `tools\Install-WindowsPrerequisite.ps1`.
3. Rerun the launcher. If the conventional local file is present, CollectiGen offers
   to verify its Authenticode signature, Microsoft signer, and minimum file version
   before asking Windows to install it.

The installer is user-supplied and remains under Microsoft's terms. It is not part
of CollectiGen's repository, public-source export, portable package, license grant,
or release inventory. Do not use an installer copied from an unknown source.

This Microsoft-signed system prerequisite is separate from CollectiGen's unsigned
portable v1.0 application boundary. Download verification, Windows warnings,
privilege expectations, and the no-installer decision are documented in
`docs/WINDOWS_DISTRIBUTION.md`.
