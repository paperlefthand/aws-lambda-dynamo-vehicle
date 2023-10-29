terraform {
  cloud {
    organization = "example-org"

    workspaces {
      name = "vehicle-rental"
    }
  }

  required_version = ">= 1.1.2"
}