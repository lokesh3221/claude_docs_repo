
from __future__ import annotations

from typing import Any

import aws_cdk as cdk
from aws_cdk import aws_ec2 as ec2, aws_iam as iam, aws_logs as logs, aws_s3 as s3
from constructs import Construct


def _s3_vpc_endpoint_policy(region: str, account_id: str) -> dict:
    """S3 endpoint policy for VPC-mode AgentCore ECR image pulls."""
    starport = f"arn:aws:s3:::prod-{region}-starport-layer-bucket/*"
    code_prefix = f"arn:aws:s3:::acr-code-*-{region}-an"
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "AllowECRLayerAccess",
                "Effect": "Allow",
                "Principal": "*",
                "Action": ["s3:GetObject"],
                "Resource": [starport],
            },
            {
                "Sid": "AllowAgentCoreCodeArtifacts",
                "Effect": "Allow",
                "Principal": "*",
                "Action": ["s3:GetObject"],
                "Resource": [code_prefix, f"{code_prefix}/*"],
            },
            {
                "Sid": "AllowAccountS3Access",
                "Effect": "Allow",
                "Principal": "*",
                "Action": "*",
                "Resource": "*",
                "Condition": {"StringEquals": {"aws:PrincipalAccount": account_id}},
            },
        ],
    }


class NetworkConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: Any,
        flow_log_bucket: s3.IBucket | None = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        vpc_cfg = config.VPC_CONFIGS

        cfn_vpc = ec2.CfnVPC(
            self,
            "VPC",
            cidr_block=vpc_cfg["VPC"]["cidr"],
            enable_dns_support=True,
            enable_dns_hostnames=True,
            tags=[{"key": "Name", "value": vpc_cfg["VPC"]["name"]}],
        )
        self.vpc_id = cfn_vpc.ref
        availability_zones = sorted(
            {sub_cfg["availability_zone"] for sub_cfg in vpc_cfg["SUBNETS"]}
        )

        igw_cfg = vpc_cfg["INTERNET_GATEWAY"]
        igw = ec2.CfnInternetGateway(
            self,
            "IGW",
            tags=[{"key": "Name", "value": igw_cfg["name"]}],
        )
        ec2.CfnVPCGatewayAttachment(
            self,
            "IGWAttach",
            vpc_id=cfn_vpc.ref,
            internet_gateway_id=igw.ref,
        )

        self.subnets: dict[str, ec2.CfnSubnet] = {}
        self.subnet_refs: dict[str, ec2.ISubnet] = {}
        for sub_cfg in vpc_cfg["SUBNETS"]:
            cid = sub_cfg["name"].replace("-", "_")
            subnet = ec2.CfnSubnet(
                self,
                cid,
                vpc_id=cfn_vpc.ref,
                cidr_block=sub_cfg["cidr"],
                availability_zone=sub_cfg["availability_zone"],
                map_public_ip_on_launch=False,
                tags=[{"key": "Name", "value": sub_cfg["name"]}],
            )
            self.subnets[sub_cfg["name"]] = subnet
            self.subnet_refs[sub_cfg["name"]] = ec2.Subnet.from_subnet_attributes(
                self,
                f"{cid}Ref",
                subnet_id=subnet.ref,
                availability_zone=sub_cfg["availability_zone"],
            )

        self._nat_gateways: dict[str, ec2.CfnNatGateway] = {}
        for nat_cfg in vpc_cfg["NAT_GATEWAYS"]:
            nat_key = nat_cfg["key"]
            eip = ec2.CfnEIP(self, f"NatEip_{nat_key}", domain="vpc")
            nat = ec2.CfnNatGateway(
                self,
                f"NAT_{nat_key}",
                subnet_id=self.subnets[nat_cfg["subnet"]].ref,
                allocation_id=eip.attr_allocation_id,
                tags=[{"key": "Name", "value": nat_cfg["name"]}],
            )
            self._nat_gateways[nat_key] = nat

        self.route_tables: dict[str, ec2.CfnRouteTable] = {}
        for rt_cfg in vpc_cfg["ROUTE_TABLES"]:
            cid = rt_cfg["name"].replace("-", "_")
            rt = ec2.CfnRouteTable(
                self,
                cid,
                vpc_id=cfn_vpc.ref,
                tags=[{"key": "Name", "value": rt_cfg["name"]}],
            )
            self.route_tables[rt_cfg["name"]] = rt

            if rt_cfg["type"] == "public":
                ec2.CfnRoute(
                    self,
                    f"{cid}_default",
                    route_table_id=rt.ref,
                    destination_cidr_block="0.0.0.0/0",
                    gateway_id=igw.ref,
                )
            else:
                nat_key = rt_cfg.get("nat_key", list(self._nat_gateways.keys())[0])
                ec2.CfnRoute(
                    self,
                    f"{cid}_default",
                    route_table_id=rt.ref,
                    destination_cidr_block="0.0.0.0/0",
                    nat_gateway_id=self._nat_gateways[nat_key].ref,
                )

            for j, sub_name in enumerate(rt_cfg["subnets"]):
                ec2.CfnSubnetRouteTableAssociation(
                    self,
                    f"{cid}_assoc_{j}",
                    subnet_id=self.subnets[sub_name].ref,
                    route_table_id=rt.ref,
                )

        self.security_groups: dict[str, ec2.CfnSecurityGroup] = {}
        self.security_group_refs: dict[str, ec2.ISecurityGroup] = {}
        for i, sg_cfg in enumerate(vpc_cfg["SECURITY_GROUPS"]):
            egress_props = [
                ec2.CfnSecurityGroup.EgressProperty(
                    ip_protocol=rule["ip_protocol"],
                    from_port=rule["from_port"],
                    to_port=rule["to_port"],
                    cidr_ip=rule["destination"],
                    description=rule.get("description", ""),
                )
                for rule in sg_cfg["outbound_rules"]
            ]
            sg = ec2.CfnSecurityGroup(
                self,
                f"SG_{i}",
                group_name=sg_cfg["name"],
                group_description=sg_cfg["description"],
                vpc_id=cfn_vpc.ref,
                security_group_egress=egress_props,
                tags=[{"key": "Name", "value": sg_cfg["name"]}],
            )
            self.security_groups[sg_cfg["name"]] = sg
            self.security_group_refs[sg_cfg["name"]] = (
                ec2.SecurityGroup.from_security_group_id(
                    self,
                    f"SGRef_{i}",
                    sg.attr_group_id,
                    mutable=False,
                )
            )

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

        _proto_map = {"TCP": "6", "UDP": "17", "-1": "-1"}
        for nacl_cfg in vpc_cfg["NETWORK_ACLS"]:
            nacl_cid = nacl_cfg["name"].replace("-", "_")
            nacl = ec2.CfnNetworkAcl(
                self,
                nacl_cid,
                vpc_id=cfn_vpc.ref,
                tags=[{"key": "Name", "value": nacl_cfg["name"]}],
            )
            for rule in nacl_cfg["inbound_rules"]:
                proto_num = _proto_map.get(str(rule["protocol"]), str(rule["protocol"]))
                ec2.CfnNetworkAclEntry(
                    self,
                    f"{nacl_cid}_in_{rule['rule_number']}",
                    network_acl_id=nacl.ref,
                    rule_number=rule["rule_number"],
                    protocol=int(proto_num),
                    rule_action=rule["action"],
                    egress=False,
                    cidr_block=rule["cidr"],
                    port_range=ec2.CfnNetworkAclEntry.PortRangeProperty(
                        from_=rule["from_port"],
                        to=rule["to_port"],
                    ) if proto_num != "-1" else None,
                )
            for rule in nacl_cfg["outbound_rules"]:
                proto_num = _proto_map.get(str(rule["protocol"]), str(rule["protocol"]))
                ec2.CfnNetworkAclEntry(
                    self,
                    f"{nacl_cid}_out_{rule['rule_number']}",
                    network_acl_id=nacl.ref,
                    rule_number=rule["rule_number"],
                    protocol=int(proto_num),
                    rule_action=rule["action"],
                    egress=True,
                    cidr_block=rule["cidr"],
                    port_range=ec2.CfnNetworkAclEntry.PortRangeProperty(
                        from_=rule["from_port"],
                        to=rule["to_port"],
                    ) if proto_num != "-1" else None,
                )
            for j, sub_name in enumerate(nacl_cfg["subnets"]):
                ec2.CfnSubnetNetworkAclAssociation(
                    self,
                    f"{nacl_cid}_assoc_{j}",
                    subnet_id=self.subnets[sub_name].ref,
                    network_acl_id=nacl.ref,
                )

        _account_policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": "*",
                    "Action": "*",
                    "Resource": "*",
                    "Condition": {
                        "StringEquals": {
                            "aws:PrincipalAccount": cdk.Aws.ACCOUNT_ID,
                        }
                    },
                }
            ],
        }
        _s3_policy = _s3_vpc_endpoint_policy(config.REGION_NAME, cdk.Aws.ACCOUNT_ID)

        for ep_cfg in vpc_cfg["ENDPOINTS"]:
            is_s3 = ep_cfg["service"].endswith(".s3")
            endpoint_policy = _s3_policy if is_s3 else _account_policy
            if ep_cfg["type"] == "Gateway":
                ec2.CfnVPCEndpoint(
                    self,
                    ep_cfg["name"],
                    vpc_id=cfn_vpc.ref,
                    service_name=ep_cfg["service"],
                    policy_document=endpoint_policy,
                    route_table_ids=[
                        self.route_tables[rt].ref for rt in ep_cfg["route_tables"]
                    ],
                )
            else:
                ec2.CfnVPCEndpoint(
                    self,
                    ep_cfg["name"],
                    vpc_id=cfn_vpc.ref,
                    service_name=ep_cfg["service"],
                    vpc_endpoint_type="Interface",
                    policy_document=endpoint_policy,
                    subnet_ids=[self.subnets[s].ref for s in ep_cfg["subnets"]],
                    security_group_ids=[
                        self.security_groups[sg].attr_group_id
                        for sg in ep_cfg.get("security_groups", [])
                    ],
                    private_dns_enabled=True,
                )

        if flow_log_bucket is not None:
            ec2.CfnFlowLog(
                self,
                "VpcFlowLog",
                resource_id=cfn_vpc.ref,
                resource_type="VPC",
                traffic_type="ALL",
                log_destination_type="s3",
                log_destination=flow_log_bucket.bucket_arn,
                log_format=(
                    "${version} ${account-id} ${interface-id} ${srcaddr} ${dstaddr} "
                    "${srcport} ${dstport} ${protocol} ${packets} ${bytes} ${start} "
                    "${end} ${action} ${log-status} ${vpc-id} ${subnet-id} ${instance-id} "
                    "${tcp-flags} ${type} ${pkt-srcaddr} ${pkt-dstaddr}"
                ),
                tags=[{"key": "Name", "value": config.VPC_FLOW_LOG_NAME}],
            )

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
