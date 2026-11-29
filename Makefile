.PHONY: fmt fmt-check init-validate validate plan apply

fmt:
	terraform fmt -recursive terraform

fmt-check:
	terraform fmt -check -recursive terraform

# Initialize provider and module dependencies without accessing remote state.
init-validate:
	terraform -chdir=terraform/bootstrap init -backend=false -input=false -lockfile=readonly
	terraform -chdir=terraform/environment init -backend=false -input=false -lockfile=readonly
	terraform -chdir=terraform/addons init -backend=false -input=false -lockfile=readonly

validate:
	terraform -chdir=terraform/bootstrap validate
	terraform -chdir=terraform/environment validate
	terraform -chdir=terraform/addons validate

plan:
	terraform -chdir=terraform/environment plan

apply:
	terraform -chdir=terraform/environment apply
