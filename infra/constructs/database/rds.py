"""Aurora PostgreSQL Serverless v2 cluster (L1 Cfn constructs)."""

from __future__ import annotations

from aws_cdk import CfnOutput, aws_rds as rds, aws_secretsmanager as secretsmanager
from constructs import Construct

from infra.cdk_utils import update_env_file


class RdsConstruct(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, network, config, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        rds_cfg = config.RDS_CONFIGS
        cluster_cfg = rds_cfg["CLUSTER"]
        instance_cfg = rds_cfg["INSTANCE"]
        sv2_cfg = rds_cfg["SERVERLESS_V2"]
        subnet_cfg = rds_cfg["SUBNET_GROUP"]

        subnet_group = rds.CfnDBSubnetGroup(
            self, "DBSubnetGroup",
            db_subnet_group_name=subnet_cfg["name"],
            db_subnet_group_description=subnet_cfg["description"],
            subnet_ids=[
                network.subnets[s].ref for s in subnet_cfg["subnets"]
            ],
        )

        sg = network.security_groups[rds_cfg["SECURITY_GROUP"]]

        cluster = rds.CfnDBCluster(
            self, "DBCluster",
            db_cluster_identifier=cluster_cfg["cluster_id"],
            engine=cluster_cfg["engine"],
            engine_version=cluster_cfg["engine_version"],
            engine_mode="provisioned",
            serverless_v2_scaling_configuration=rds.CfnDBCluster.ServerlessV2ScalingConfigurationProperty(
                min_capacity=sv2_cfg["min_capacity"],
                max_capacity=sv2_cfg["max_capacity"],
            ),
            master_username=cluster_cfg["master_username"],
            manage_master_user_password=True,
            database_name=cluster_cfg["database_name"],
            port=cluster_cfg["port"],
            db_subnet_group_name=subnet_group.ref,
            vpc_security_group_ids=[sg.attr_group_id],
            storage_encrypted=cluster_cfg["storage_encrypted"],
            deletion_protection=cluster_cfg["deletion_protection"],
            enable_iam_database_authentication=cluster_cfg["iam_auth"],
            backup_retention_period=cluster_cfg["backup_retention_days"],
            enable_http_endpoint=True,
        )

        instance = rds.CfnDBInstance(
            self, "DBInstance",
            db_instance_identifier=instance_cfg["instance_id"],
            db_cluster_identifier=cluster.ref,
            db_instance_class=instance_cfg["instance_class"],
            engine=cluster_cfg["engine"],
            engine_version=cluster_cfg["engine_version"],
            enable_performance_insights=False,
            monitoring_interval=0,
        )
        instance.add_dependency(cluster)

        # Expose instance so dependents can wait for it (endpoint DNS resolves
        # only after at least one instance is healthy).
        self.db_instance = instance

        self.db_endpoint = cluster.attr_endpoint_address
        self.db_port = cluster_cfg["port"]
        self.db_name = cluster_cfg["database_name"]
        self.db_secret_arn = cluster.attr_master_user_secret_secret_arn
        self.db_secret = secretsmanager.Secret.from_secret_complete_arn(
            self, "DbSecret",
            secret_complete_arn=cluster.attr_master_user_secret_secret_arn,
        )
        self.db_secret_name = self.db_secret.secret_name
        self.cluster_arn = cluster.attr_db_cluster_arn

        CfnOutput(self, "RDSEndpoint", value=cluster.attr_endpoint_address)
        CfnOutput(self, "RDSSecretArn", value=cluster.attr_master_user_secret_secret_arn)
        CfnOutput(self, "RDSClusterArn", value=cluster.attr_db_cluster_arn)

        env_entries: dict[str, str] = {}
        env_entries[cluster_cfg["env_key"]] = cluster_cfg["cluster_id"]
        env_entries[instance_cfg["env_key"]] = instance_cfg["instance_id"]
        env_entries["RDS_DB_NAME"] = cluster_cfg["database_name"]
        env_entries["RDS_PORT"] = str(cluster_cfg["port"])
        env_entries["RDS_MASTER_USERNAME"] = cluster_cfg["master_username"]
        update_env_file(env_entries)
