"""VPC, subnets, route tables, IGW, NAT, endpoints, and security groups (all Cfn L1)."""

from __future__ import annotations

from aws_cdk import aws_ec2 as ec2
from constructs import Construct

from infra.cdk_utils import update_env_file


class NetworkConstruct(Construct):
    """Low-level VPC build — exact control over CIDRs, route tables, and endpoints."""

    def __init__(self, scope: Construct, construct_id: str, *, config, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        vpc_cfg = config.VPC_CONFIGS

        cfn_vpc = ec2.CfnVPC(
            self, "VPC",
            cidr_block=vpc_cfg["VPC"]["cidr"],
            enable_dns_support=True,
            enable_dns_hostnames=True,
            tags=[{"key": "Name", "value": vpc_cfg["VPC"]["name"]}],
        )
        self.vpc_id = cfn_vpc.ref
        availability_zones = sorted({sub_cfg["availability_zone"] for sub_cfg in vpc_cfg["SUBNETS"]})

        igw_cfg = vpc_cfg["INTERNET_GATEWAY"]
        igw = ec2.CfnInternetGateway(
            self, "IGW",
            tags=[{"key": "Name", "value": igw_cfg["name"]}],
        )
        ec2.CfnVPCGatewayAttachment(
            self, "IGWAttach",
            vpc_id=cfn_vpc.ref,
            internet_gateway_id=igw.ref,
        )

        self.subnets: dict[str, ec2.CfnSubnet] = {}
        self.subnet_refs: dict[str, ec2.ISubnet] = {}
        for sub_cfg in vpc_cfg["SUBNETS"]:
            cid = sub_cfg["name"].replace("-", "_")
            subnet = ec2.CfnSubnet(
                self, cid,
                vpc_id=cfn_vpc.ref,
                cidr_block=sub_cfg["cidr"],
                availability_zone=sub_cfg["availability_zone"],
                map_public_ip_on_launch=(sub_cfg["type"] == "public"),
                tags=[{"key": "Name", "value": sub_cfg["name"]}],
            )
            self.subnets[sub_cfg["name"]] = subnet
            self.subnet_refs[sub_cfg["name"]] = ec2.Subnet.from_subnet_attributes(
                self,
                f"{cid}Ref",
                subnet_id=subnet.ref,
                availability_zone=sub_cfg["availability_zone"],
            )

        nat_cfg = vpc_cfg["NAT_GATEWAY"]
        eip = ec2.CfnEIP(self, "NatEip", domain="vpc")
        nat = ec2.CfnNatGateway(
            self, "NATGateway",
            subnet_id=self.subnets[nat_cfg["subnet"]].ref,
            allocation_id=eip.attr_allocation_id,
            tags=[{"key": "Name", "value": nat_cfg["name"]}],
        )

        self.route_tables: dict[str, ec2.CfnRouteTable] = {}
        for rt_cfg in vpc_cfg["ROUTE_TABLES"]:
            cid = rt_cfg["name"].replace("-", "_")
            rt = ec2.CfnRouteTable(
                self, cid,
                vpc_id=cfn_vpc.ref,
                tags=[{"key": "Name", "value": rt_cfg["name"]}],
            )
            self.route_tables[rt_cfg["name"]] = rt

            if rt_cfg["type"] == "public":
                ec2.CfnRoute(
                    self, f"{cid}_default",
                    route_table_id=rt.ref,
                    destination_cidr_block="0.0.0.0/0",
                    gateway_id=igw.ref,
                )
            else:
                ec2.CfnRoute(
                    self, f"{cid}_default",
                    route_table_id=rt.ref,
                    destination_cidr_block="0.0.0.0/0",
                    nat_gateway_id=nat.ref,
                )

            for j, sub_name in enumerate(rt_cfg["subnets"]):
                ec2.CfnSubnetRouteTableAssociation(
                    self, f"{cid}_assoc_{j}",
                    subnet_id=self.subnets[sub_name].ref,
                    route_table_id=rt.ref,
                )

        self.security_groups: dict[str, ec2.CfnSecurityGroup] = {}
        self.security_group_refs: dict[str, ec2.ISecurityGroup] = {}
        for i, sg_cfg in enumerate(vpc_cfg["SECURITY_GROUPS"]):
            # AWS-0104: egress is defined INLINE here (not as separate
            # CfnSecurityGroupEgress resources). Inline egress suppresses the
            # default allow-all-egress rule AWS would otherwise add, so traffic
            # is restricted to exactly the rules in config.
            egress_props = []
            for rule in sg_cfg["outbound_rules"]:
                ep: dict = {
                    "ip_protocol": rule["ip_protocol"],
                    "cidr_ip": rule["destination"],
                    "description": rule.get("description", ""),
                }
                if rule["ip_protocol"] != "-1":
                    ep["from_port"] = rule["from_port"]
                    ep["to_port"] = rule["to_port"]
                egress_props.append(ec2.CfnSecurityGroup.EgressProperty(**ep))

            sg = ec2.CfnSecurityGroup(
                self, f"SG_{i}",
                group_name=sg_cfg["name"],
                group_description=sg_cfg["description"],
                vpc_id=cfn_vpc.ref,
                security_group_egress=egress_props,
                tags=[{"key": "Name", "value": sg_cfg["name"]}],
            )
            self.security_groups[sg_cfg["name"]] = sg
            self.security_group_refs[sg_cfg["name"]] = ec2.SecurityGroup.from_security_group_id(
                self,
                f"SGRef_{i}",
                sg.attr_group_id,
                mutable=False,
            )

        # Ingress rules (second pass so cross-SG references resolve)
        for i, sg_cfg in enumerate(vpc_cfg["SECURITY_GROUPS"]):
            sg = self.security_groups[sg_cfg["name"]]
            for j, rule in enumerate(sg_cfg["inbound_rules"]):
                props: dict = {
                    "ip_protocol": rule["ip_protocol"],
                    "from_port": rule["from_port"],
                    "to_port": rule["to_port"],
                    "group_id": sg.attr_group_id,
                    "description": rule.get("description", ""),
                }
                if "source_sg" in rule:
                    props["source_security_group_id"] = (
                        self.security_groups[rule["source_sg"]].attr_group_id
                    )
                else:
                    props["cidr_ip"] = rule["cidr"]
                ec2.CfnSecurityGroupIngress(self, f"SGIn_{i}_{j}", **props)

        # Egress rules are defined inline on each CfnSecurityGroup above
        # (AWS-0104) — no separate CfnSecurityGroupEgress resources, which would
        # otherwise stack on top of AWS's default allow-all egress.

        nacl_cfg = vpc_cfg["NETWORK_ACL"]
        nacl = ec2.CfnNetworkAcl(
            self, "NACL",
            vpc_id=cfn_vpc.ref,
            tags=[{"key": "Name", "value": nacl_cfg["name"]}],
        )
        ec2.CfnNetworkAclEntry(
            self, "NACLInboundAllow",
            network_acl_id=nacl.ref,
            rule_number=100,
            protocol=-1,
            rule_action="allow",
            egress=False,
            cidr_block="0.0.0.0/0",
        )
        ec2.CfnNetworkAclEntry(
            self, "NACLOutboundAllow",
            network_acl_id=nacl.ref,
            rule_number=100,
            protocol=-1,
            rule_action="allow",
            egress=True,
            cidr_block="0.0.0.0/0",
        )
        for j, sub_name in enumerate(nacl_cfg["subnets"]):
            ec2.CfnSubnetNetworkAclAssociation(
                self, f"NACLAssoc_{j}",
                subnet_id=self.subnets[sub_name].ref,
                network_acl_id=nacl.ref,
            )

        for ep_cfg in vpc_cfg["ENDPOINTS"]:
            if ep_cfg["type"] == "Gateway":
                ec2.CfnVPCEndpoint(
                    self, ep_cfg["name"],
                    vpc_id=cfn_vpc.ref,
                    service_name=ep_cfg["service"],
                    route_table_ids=[
                        self.route_tables[rt].ref for rt in ep_cfg["route_tables"]
                    ],
                )
            else:
                ec2.CfnVPCEndpoint(
                    self, ep_cfg["name"],
                    vpc_id=cfn_vpc.ref,
                    service_name=ep_cfg["service"],
                    vpc_endpoint_type="Interface",
                    subnet_ids=[
                        self.subnets[s].ref for s in ep_cfg["subnets"]
                    ],
                    security_group_ids=[
                        self.security_groups[sg].attr_group_id
                        for sg in ep_cfg.get("security_groups", [])
                    ],
                    private_dns_enabled=True,
                )

        env_entries: dict[str, str] = {}
        if "env_key" in vpc_cfg["VPC"]:
            env_entries[vpc_cfg["VPC"]["env_key"]] = vpc_cfg["VPC"]["name"]
        for sub_cfg in vpc_cfg["SUBNETS"]:
            if "env_key" in sub_cfg:
                env_entries[sub_cfg["env_key"]] = sub_cfg["name"]
        for sg_cfg in vpc_cfg["SECURITY_GROUPS"]:
            if "env_key" in sg_cfg:
                env_entries[sg_cfg["env_key"]] = sg_cfg["name"]
        if "env_key" in nacl_cfg:
            env_entries[nacl_cfg["env_key"]] = nacl_cfg["name"]
        update_env_file(env_entries)

        app_subnet_names = set(config.PRIVATE_APP_SUBNET_NAMES)
        private_app_subnet_ids = [
            self.subnets[sub_cfg["name"]].ref
            for sub_cfg in vpc_cfg["SUBNETS"]
            if sub_cfg["name"] in app_subnet_names
        ]
        public_subnet_ids = [
            self.subnets[sub_cfg["name"]].ref
            for sub_cfg in vpc_cfg["SUBNETS"]
            if sub_cfg["type"] == "public"
        ]
        self.lambda_subnets = [
            self.subnet_refs[sub_cfg["name"]]
            for sub_cfg in vpc_cfg["SUBNETS"]
            if sub_cfg["name"] in app_subnet_names
        ]
        self.vpc = ec2.Vpc.from_vpc_attributes(
            self,
            "VpcRef",
            vpc_id=cfn_vpc.ref,
            availability_zones=availability_zones,
            private_subnet_ids=private_app_subnet_ids,
            public_subnet_ids=public_subnet_ids,
        )
