.PHONY: check validate test package

check: validate test package

validate:
	python3 scripts/validate_skill.py .

test:
	python3 -m unittest discover -s tests -v

package:
	python3 scripts/package_skill.py . dist
