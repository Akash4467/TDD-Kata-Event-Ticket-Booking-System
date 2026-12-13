# Lists the accounts registered on the live site, with their bookings (read-only).
# Needs the AWS CLI signed in to the account that runs the site.
#   powershell -ExecutionPolicy Bypass -File scripts\list-users.ps1
$ErrorActionPreference = 'Stop'
$region = 'ap-south-1'
$instance = 'i-028441c8eb5dfbfc0'
$sql = "select u.email, u.role, to_char(u.created_at at time zone 'Asia/Kolkata','YYYY-MM-DD HH24:MI') as registered_ist, count(b.id) as bookings from users u left join bookings b on b.user_id = u.id group by u.id order by u.created_at;"

$params = Join-Path $env:TEMP 'tickets-list-users.json'
@{ commands = @("cd /opt/tickets && docker compose exec -T postgres psql -U tickets -d tickets -c `"$sql`"") } |
  ConvertTo-Json -Compress | Set-Content -Encoding ascii $params

$id = aws ssm send-command --region $region --instance-ids $instance --document-name AWS-RunShellScript `
  --comment 'read-only user list' --parameters "file://$params" --query Command.CommandId --output text
do {
  Start-Sleep -Seconds 2
  $status = aws ssm get-command-invocation --region $region --command-id $id --instance-id $instance --query Status --output text 2>$null
} while ($status -in @('Pending', 'InProgress', 'Delayed', $null, ''))

aws ssm get-command-invocation --region $region --command-id $id --instance-id $instance --query StandardOutputContent --output text
if ($status -ne 'Success') { Write-Error "Command finished with status $status" }
