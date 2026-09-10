V ?=
.PHONY: check test build package release
check:
	python3 scripts/release.py check
	python3 -m unittest discover -s scripts/tests -v
	git diff --check
test:
	xcodebuild test -project Dayflow/Dayflow.xcodeproj -scheme Dayflow -configuration Debug -destination 'platform=macOS' -only-testing:DayflowTests CODE_SIGNING_ALLOWED=NO
build:
	xcodebuild build -project Dayflow/Dayflow.xcodeproj -scheme Dayflow -configuration Release -destination 'generic/platform=macOS' -derivedDataPath build CODE_SIGNING_ALLOWED=NO ONLY_ACTIVE_ARCH=NO 'ARCHS=arm64 x86_64'
package:
	bash scripts/release_dmg.sh
release:
	python3 scripts/release.py release $(if $(V),--version '$(V)',)
