# One free Oracle Cloud server for VirtuDan, with its network. See DEPLOY.md.
terraform {
  required_version = ">= 1.5"
  required_providers {
    oci = {
      source  = "oracle/oci"
      version = "~> 9.15"
    }
  }
}

# Reads the account, key and region from ~/.oci/config.
provider "oci" {
  config_file_profile = "DEFAULT"
}

variable "tenancy_ocid" {
  description = "The value of 'tenancy' in ~/.oci/config"
  type        = string
}

variable "server" {
  description = "Which free server to create: arm or amd"
  type        = string
  default     = "arm"
  validation {
    condition     = contains(["arm", "amd"], var.server)
    error_message = "Choose arm or amd."
  }
}

variable "ssh_public_key" {
  description = "The key you will use to log in to the server"
  type        = string
  default     = "~/.ssh/virtudan_oracle.pub"
}

locals {
  # Both stay within Always Free: up to 2 Arm processors with 12 GB in total, or 2 AMD micro servers.
  servers = {
    arm = { shape = "VM.Standard.A1.Flex", size = [{ ocpus = 1, memory_in_gbs = 2 }] }
    amd = { shape = "VM.Standard.E2.1.Micro", size = [] } # fixed size: 1 GB
  }
  server = local.servers[var.server]
}

data "oci_identity_availability_domains" "all" {
  compartment_id = var.tenancy_ocid
}

data "oci_core_images" "ubuntu" {
  compartment_id           = var.tenancy_ocid
  operating_system         = "Canonical Ubuntu"
  operating_system_version = "24.04"
  shape                    = local.server.shape
  sort_by                  = "TIMECREATED"
  sort_order               = "DESC"
}

resource "oci_core_vcn" "main" {
  compartment_id = var.tenancy_ocid
  display_name   = "virtudan"
  cidr_blocks    = ["10.0.0.0/16"]
}

resource "oci_core_internet_gateway" "main" {
  compartment_id = var.tenancy_ocid
  vcn_id         = oci_core_vcn.main.id
  display_name   = "virtudan"
}

resource "oci_core_route_table" "main" {
  compartment_id = var.tenancy_ocid
  vcn_id         = oci_core_vcn.main.id
  display_name   = "virtudan"
  route_rules {
    destination       = "0.0.0.0/0"
    network_entity_id = oci_core_internet_gateway.main.id
  }
}

resource "oci_core_security_list" "main" {
  compartment_id = var.tenancy_ocid
  vcn_id         = oci_core_vcn.main.id
  display_name   = "virtudan"

  egress_security_rules {
    destination = "0.0.0.0/0"
    protocol    = "all"
  }

  # SSH (with a key only), and the website.
  dynamic "ingress_security_rules" {
    for_each = [22, 80, 443]
    content {
      source   = "0.0.0.0/0"
      protocol = "6" # TCP
      tcp_options {
        min = ingress_security_rules.value
        max = ingress_security_rules.value
      }
    }
  }
}

resource "oci_core_subnet" "main" {
  compartment_id    = var.tenancy_ocid
  vcn_id            = oci_core_vcn.main.id
  display_name      = "virtudan"
  cidr_block        = "10.0.0.0/24"
  route_table_id    = oci_core_route_table.main.id
  security_list_ids = [oci_core_security_list.main.id]
}

resource "oci_core_instance" "main" {
  compartment_id      = var.tenancy_ocid
  availability_domain = data.oci_identity_availability_domains.all.availability_domains[0].name
  display_name        = "virtudan"
  shape               = local.server.shape

  dynamic "shape_config" {
    for_each = local.server.size
    content {
      ocpus         = shape_config.value.ocpus
      memory_in_gbs = shape_config.value.memory_in_gbs
    }
  }

  source_details {
    source_type = "image"
    source_id   = data.oci_core_images.ubuntu.images[0].id
  }

  create_vnic_details {
    subnet_id        = oci_core_subnet.main.id
    assign_public_ip = true
  }

  metadata = {
    ssh_authorized_keys = file(pathexpand(var.ssh_public_key))
  }

  # Once the server exists, a later apply must never change or replace it.
  lifecycle {
    ignore_changes  = all
    prevent_destroy = true
  }
}

output "server" {
  value = "${oci_core_instance.main.shape}, login: ubuntu@${oci_core_instance.main.public_ip}"
}
