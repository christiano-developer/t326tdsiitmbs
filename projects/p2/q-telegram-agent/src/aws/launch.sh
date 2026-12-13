#!/bin/bash
# Launch the agent box with the AWS CLI (alternative to the console / an AI agent with the AWS connector).
# Prereqs: AWS CLI v2 logged in (`aws login` or a profile) as a user allowed by TDSAgentClaudeAccess.json
# (or an admin), and the role tds-agent-ec2-role already created (see deploy.md §1).
set -euo pipefail
export AWS_REGION=ap-south-1

AMI=$(aws ssm get-parameter \
  --name /aws/service/canonical/ubuntu/server/24.04/stable/current/arm64/hvm/ebs-gp3/ami-id \
  --query Parameter.Value --output text)
VPC=$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)

SG=$(aws ec2 create-security-group --group-name tds-agent-no-inbound \
  --description "tds-agent: no inbound, SSM only" --vpc-id "$VPC" \
  --tag-specifications 'ResourceType=security-group,Tags=[{Key=Project,Value=tds-agent}]' \
  --query GroupId --output text)            # no ingress rules are ever added

cat > /tmp/tds-user-data.sh <<'EOF'
#!/bin/bash
set -eux
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3-venv python3-pip git jq curl debootstrap build-essential pkg-config \
  libprotobuf-dev protobuf-compiler libnl-route-3-dev bison flex unzip
snap list amazon-ssm-agent || snap install amazon-ssm-agent --classic
touch /var/lib/tds-userdata-done
EOF

IID=$(aws ec2 run-instances --image-id "$AMI" --instance-type t4g.small --count 1 \
  --security-group-ids "$SG" \
  --iam-instance-profile Name=tds-agent-ec2-role \
  --metadata-options HttpTokens=required,HttpEndpoint=enabled,HttpPutResponseHopLimit=1 \
  --block-device-mappings 'DeviceName=/dev/sda1,Ebs={VolumeSize=20,VolumeType=gp3,Encrypted=true,DeleteOnTermination=true}' \
  --user-data file:///tmp/tds-user-data.sh \
  --tag-specifications \
    'ResourceType=instance,Tags=[{Key=Project,Value=tds-agent},{Key=Name,Value=tds-agent}]' \
    'ResourceType=volume,Tags=[{Key=Project,Value=tds-agent}]' \
  --query 'Instances[0].InstanceId' --output text)

echo "Instance: $IID  (security group $SG)"
aws ec2 wait instance-running --instance-ids "$IID"
echo "Running. Wait ~2 min, then check it is Online in SSM:"
echo "  aws ssm describe-instance-information --filters Key=InstanceIds,Values=$IID --query 'InstanceInformationList[0].PingStatus'"
