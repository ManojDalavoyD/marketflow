output "alb_dns_name" {
  value       = aws_lb.main.dns_name
  description = "Public ALB DNS name for MarketFlow UI & API"
}

output "s3_buckets" {
  value       = { for k, b in aws_s3_bucket.buckets : k => b.id }
  description = "MarketFlow S3 bucket names"
}

output "sqs_intake_queue_url" {
  value       = aws_sqs_queue.intake_events.url
  description = "SQS queue URL for S3 landing arrival notifications"
}

output "rds_endpoint" {
  value       = aws_db_instance.postgres.endpoint
  description = "Company/LBG PostgreSQL RDS endpoint"
}

output "acxiom_rds_endpoint" {
  value       = aws_db_instance.acxiom_postgres.endpoint
  description = "Separate Acxiom External Vendor PostgreSQL RDS endpoint"
}

output "redis_endpoint" {
  value       = aws_elasticache_cluster.redis.cache_nodes[0].address
  description = "ElastiCache Redis endpoint"
}

output "ecr_api_repository" {
  value = aws_ecr_repository.api.repository_url
}

output "ecr_frontend_repository" {
  value = aws_ecr_repository.frontend.repository_url
}
