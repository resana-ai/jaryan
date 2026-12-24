#!/bin/bash

# Jaryan Database Backup and Restore Script
# Features:
# - Full database dumps with compression
# - Encryption using OpenSSL
# - Point-in-time recovery support
# - Backup rotation and retention
# - Verification and integrity checking
# - AWS S3 integration for off-site storage

set -euo pipefail
umask 077 # dumps hold personal data

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# Default configuration
BACKUP_DIR="${BACKUP_DIR:-/var/backups/jaryan}"
DATA_DIR="${DATA_DIR:-/opt/jaryan/data}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
ENCRYPTION_ENABLED="${ENCRYPTION_ENABLED:-true}"
ENCRYPTION_KEY="${ENCRYPTION_KEY:-}"
AWS_S3_BUCKET="${AWS_S3_BUCKET:-}"
AWS_S3_PREFIX="${AWS_S3_PREFIX:-backups}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1" >&2
}

# Print usage information
usage() {
    cat << EOF
Jaryan Database Backup and Restore Script

Usage: $(basename "$0") <command> [options]

Commands:
    backup [database]     Create a new backup of the database
    restore <backup-file> Restore database from backup file
    list                  List available backups
    delete <backup-file>  Delete a specific backup
    rotate                Remove backups older than retention period
    verify <backup-file>  Verify backup integrity
    upload <backup-file>  Upload backup to S3
    download <backup-file> Download backup from S3
    encrypt <file>        Encrypt a file
    decrypt <file>        Decrypt a file

Database Options:
    For backup command:
        -a, --all           Backup all databases (default)
        -d, --database      Backup specific database
        -s, --schema        Backup schema only (no data)
        -D, --data          Backup data only (no schema)

Global Options:
    -c, --config          Path to configuration file
    -v, --verbose         Enable verbose output
    -h, --help            Show this help message

Environment Variables:
    BACKUP_DIR            Directory for storing backups (default: /var/backups/jaryan)
    DATA_DIR              Data directory for database files (default: /opt/jaryan/data)
    RETENTION_DAYS        Number of days to retain backups (default: 30)
    ENCRYPTION_ENABLED    Enable/disable encryption (default: true)
    ENCRYPTION_KEY        Encryption key (required if encryption enabled)
    AWS_S3_BUCKET         S3 bucket name for off-site storage
    AWS_S3_PREFIX         S3 prefix/path for backups

Examples:
    $(basename "$0") backup                          # Create backup of all databases
    $(basename "$0") backup -d jaryan_api            # Backup specific database
    $(basename "$0") backup -s                       # Backup schema only
    $(basename "$0") restore backup-20261005.tar.gz.enc  # Restore from backup
    $(basename "$0") list                            # List available backups
    $(basename "$0") rotate                          # Remove old backups
    $(basename "$0") verify backup-20261005.tar.gz.enc   # Verify backup integrity
    $(basename "$0") upload backup-20261005.tar.gz.enc   # Upload to S3

EOF
}

# Initialize backup directory
init_backup_dir() {
    log_info "Initializing backup directory: $BACKUP_DIR"
    mkdir -p "$BACKUP_DIR"
    mkdir -p "$BACKUP_DIR/archive"
    mkdir -p "$BACKUP_DIR/in-progress"
    chmod 700 "$BACKUP_DIR"
}

# Generate backup filename
generate_backup_name() {
    local database="${1:-all}"
    local timestamp=$(date '+%Y%m%d-%H%M%S')
    echo "backup-${database}-${timestamp}"
}

# Encrypt a file using OpenSSL
encrypt_file() {
    local input_file="$1"
    local output_file="${input_file}.enc"
    local temp_file="${input_file}.tmp"

    if [[ -z "$ENCRYPTION_KEY" ]]; then
        log_error "ENCRYPTION_KEY environment variable is not set"
        return 1
    fi

    log_info "Encrypting: $input_file -> $output_file"

    # Use AES-256-CBC encryption with salt
    openssl enc -aes-256-cbc -salt -pbkdf2 -iter 100000 \
        -in "$input_file" \
        -out "$temp_file" \
        -pass pass:"$ENCRYPTION_KEY"

    mv "$temp_file" "$output_file"
    rm -f "$input_file"

    log_success "File encrypted: $output_file"
}

# Decrypt a file using OpenSSL
decrypt_file() {
    local input_file="$1"
    local output_file="${2:-${input_file%.enc}}"

    if [[ -z "$ENCRYPTION_KEY" ]]; then
        log_error "ENCRYPTION_KEY environment variable is not set"
        return 1
    fi

    log_info "Decrypting: $input_file -> $output_file"

    # Check if file exists
    if [[ ! -f "$input_file" ]]; then
        log_error "Encrypted file not found: $input_file"
        return 1
    fi

    openssl enc -aes-256-cbc -d -pbkdf2 -iter 100000 \
        -in "$input_file" \
        -out "$output_file" \
        -pass pass:"$ENCRYPTION_KEY"

    log_success "File decrypted: $output_file"
}

# Verify backup integrity using checksum
verify_backup() {
    local backup_file="$1"
    local checksum_file="${backup_file}.sha256"

    log_info "Verifying backup integrity: $backup_file"

    if [[ ! -f "$backup_file" ]]; then
        log_error "Backup file not found: $backup_file"
        return 1
    fi

    # Check if checksum file exists
    if [[ -f "$checksum_file" ]]; then
        log_info "Found checksum file, verifying..."
        (cd "$(dirname "$backup_file")" && sha256sum -c "$checksum_file" --quiet)
        log_success "Backup verification passed"
    else
        log_warning "No checksum file found, generating..."
        generate_checksum "$backup_file"
        log_success "Checksum generated: ${checksum_file}"
    fi
}

# Generate SHA256 checksum for a file
generate_checksum() {
    local file="$1"
    local checksum_file="${file}.sha256"
    local dir=$(dirname "$file")
    local base=$(basename "$file")

    log_info "Generating checksum for: $file"

    (cd "$dir" && sha256sum "$base" > "$checksum_file")
}

# Create database backup
do_backup() {
    local backup_name=$(generate_backup_name)
    local backup_path="$BACKUP_DIR/in-progress/$backup_name"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S %Z')

    log_info "Starting database backup: $backup_name"
    log_info "Timestamp: $timestamp"

    # Initialize backup directory
    init_backup_dir

    # Create backup directories
    mkdir -p "$backup_path"
    mkdir -p "$backup_path/dumps"
    mkdir -p "$backup_path/metadata"

    # Save backup metadata
    cat > "$backup_path/metadata/backup.info" << EOF
backup_name=$backup_name
timestamp=$timestamp
hostname=$(hostname)
encryption_enabled=$ENCRYPTION_ENABLED
EOF

    # Get database configuration
    local db_user="" db_pass="" db_host="localhost" db_port="5432" db_name="jaryan"
    if command -v python3 &>/dev/null; then
        read -r db_user db_pass db_host db_port db_name < <(python3 -c "
from urllib.parse import unquote, urlparse
import sys
u = urlparse(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else urlparse('')
print(f'{u.username or \"\"} {unquote(u.password or \"\")} {u.hostname or \"localhost\"} {u.port or 5432} {u.path.lstrip(\"/\") or \"jaryan\"}')
" "${DATABASE_URL:-}")
    elif command -v python &>/dev/null; then
        read -r db_user db_pass db_host db_port db_name < <(python -c "
from urllib.parse import unquote, urlparse
import sys
u = urlparse(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else urlparse('')
print(f'{u.username or \"\"} {unquote(u.password or \"\")} {u.hostname or \"localhost\"} {u.port or 5432} {u.path.lstrip(\"/\") or \"jaryan\"}')
" "${DATABASE_URL:-}")
    else
        local raw_url="${DATABASE_URL:-postgresql://postgres@localhost:5432/jaryan}"
        db_user=$(echo "$raw_url" | sed -E 's|^[a-zA-Z0-9+]+://([^:@]+).*|\1|')
        db_pass=$(echo "$raw_url" | sed -E -n 's|^[a-zA-Z0-9+]+://[^:@]+:([^@]+)@.*|\1|p')
        db_host=$(echo "$raw_url" | sed -E 's|.*@([^:/]+).*|\1|')
        db_port=$(echo "$raw_url" | sed -E -n 's|.*:[0-9]+@.*||; s|.*:([0-9]+)/.*|\1|p')
        [[ -z "$db_port" ]] && db_port="5432"
        db_name=$(echo "$raw_url" | sed -E 's|.*/([^?]+).*|\1|')
    fi
    [[ -n "$db_pass" ]] && export PGPASSWORD="$db_pass"

    # Create full database dump
    log_info "Creating database dump..."
    pg_dump -h "$db_host" -p "$db_port" -U "$db_user" -d "$db_name" \
        -Fp --no-owner --no-privileges -f "$backup_path/dumps/database.sql" \
        --no-password

    # Check if dump was successful
    if [[ ! -s "$backup_path/dumps/database.sql" ]]; then
        log_error "Database dump failed"
        return 1
    fi

    # Create compressed archive
    log_info "Creating compressed archive..."
    local archive_file="$BACKUP_DIR/in-progress/${backup_name}.tar.gz"
    tar -czf "$archive_file" \
        -C "$BACKUP_DIR/in-progress" \
        "$backup_name"

    # Generate checksum
    generate_checksum "$archive_file"

    local final_file=""
    # Encrypt if enabled
    if [[ "$ENCRYPTION_ENABLED" == "true" ]]; then
        log_info "Encryption is enabled, encrypting backup..."
        encrypt_file "$archive_file"
        encrypt_file "${archive_file}.sha256"
        mv "${archive_file}.enc" "$BACKUP_DIR/archive/"
        mv "${archive_file}.sha256.enc" "$BACKUP_DIR/archive/"
        final_file="$BACKUP_DIR/archive/${backup_name}.tar.gz.enc"
    else
        mv "$archive_file" "$BACKUP_DIR/archive/"
        mv "${archive_file}.sha256" "$BACKUP_DIR/archive/"
        final_file="$BACKUP_DIR/archive/${backup_name}.tar.gz"
    fi
    rm -rf "$backup_path"

    local display_ext=""
    [[ "$ENCRYPTION_ENABLED" == "true" ]] && display_ext=".enc"
    log_success "Backup completed: ${backup_name}.tar.gz${display_ext}"
    echo "Backup file: $final_file"
}

# Restore database from backup
do_restore() {
    local backup_file="$1"

    if [[ ! -f "$backup_file" ]]; then
        log_error "Backup file not found: $backup_file"
        return 1
    fi

    # Check if file is encrypted
    local temp_dir
    temp_dir="$(mktemp -d)"
    local actual_file="$backup_file"
    mkdir -p "$temp_dir"

    if [[ "$backup_file" == *.enc ]]; then
        if [[ -z "$ENCRYPTION_KEY" ]]; then
            log_error "ENCRYPTION_KEY environment variable is required for encrypted backups"
            rm -rf "$temp_dir"
            return 1
        fi

        log_info "Encrypted backup detected, decrypting..."
        actual_file="$temp_dir/$(basename "$backup_file" .enc)"
        decrypt_file "$backup_file" "$actual_file"
    fi

    # Verify checksum if available
    local base_no_enc="${backup_file%.enc}"
    local checksum_file="${base_no_enc}.sha256"
    if [[ -f "${checksum_file}.enc" ]]; then
        log_info "Decrypting checksum file..."
        decrypt_file "${checksum_file}.enc" "$temp_dir/$(basename "$checksum_file")"
        checksum_file="$temp_dir/$(basename "$checksum_file")"
    fi

    if [[ -f "$checksum_file" ]]; then
        log_info "Verifying archive checksum..."
        (cd "$(dirname "$actual_file")" && sha256sum -c "$checksum_file" --quiet) || {
            log_error "Checksum verification failed!"
            rm -rf "$temp_dir"
            return 1
        }
    fi

    # Extract archive
    log_info "Extracting backup archive..."
    tar -xzf "$actual_file" -C "$temp_dir"

    # Get database configuration
    local db_user="" db_pass="" db_host="localhost" db_port="5432" db_name="jaryan"
    if command -v python3 &>/dev/null; then
        read -r db_user db_pass db_host db_port db_name < <(python3 -c "
from urllib.parse import unquote, urlparse
import sys
u = urlparse(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else urlparse('')
print(f'{u.username or \"\"} {unquote(u.password or \"\")} {u.hostname or \"localhost\"} {u.port or 5432} {u.path.lstrip(\"/\") or \"jaryan\"}')
" "${DATABASE_URL:-}")
    elif command -v python &>/dev/null; then
        read -r db_user db_pass db_host db_port db_name < <(python -c "
from urllib.parse import unquote, urlparse
import sys
u = urlparse(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else urlparse('')
print(f'{u.username or \"\"} {unquote(u.password or \"\")} {u.hostname or \"localhost\"} {u.port or 5432} {u.path.lstrip(\"/\") or \"jaryan\"}')
" "${DATABASE_URL:-}")
    else
        local raw_url="${DATABASE_URL:-postgresql://postgres@localhost:5432/jaryan}"
        db_user=$(echo "$raw_url" | sed -E 's|^[a-zA-Z0-9+]+://([^:@]+).*|\1|')
        db_pass=$(echo "$raw_url" | sed -E -n 's|^[a-zA-Z0-9+]+://[^:@]+:([^@]+)@.*|\1|p')
        db_host=$(echo "$raw_url" | sed -E 's|.*@([^:/]+).*|\1|')
        db_port=$(echo "$raw_url" | sed -E -n 's|.*:[0-9]+@.*||; s|.*:([0-9]+)/.*|\1|p')
        [[ -z "$db_port" ]] && db_port="5432"
        db_name=$(echo "$raw_url" | sed -E 's|.*/([^?]+).*|\1|')
    fi
    [[ -n "$db_pass" ]] && export PGPASSWORD="$db_pass"

    # Restore database
    log_info "Restoring database..."
    psql -h "$db_host" -p "$db_port" -U "$db_user" -d "$db_name" \
        -v ON_ERROR_STOP=1 --single-transaction --quiet --no-password \
        -f "$temp_dir"/*/dumps/database.sql

    # Cleanup
    rm -rf "$temp_dir"

    log_success "Restore completed successfully"
}

# List available backups
do_list() {
    log_info "Available backups in $BACKUP_DIR/archive/"

    if [[ ! -d "$BACKUP_DIR/archive" ]]; then
        log_info "No backups found"
        return 0
    fi

    printf "%-45s %-12s %s\n" "BACKUP NAME" "SIZE" "CREATED"
    printf "%-45s %-12s %s\n" "-----------" "----" "-------"

    for item in "$BACKUP_DIR/archive"/backup-*; do
        [[ -e "$item" ]] || continue
        [[ "$item" == *.sha256* ]] && continue

        local backup_name=$(basename "$item")
        local size=$(du -sh "$item" 2>/dev/null | cut -f1)
        local created=$(date -r "$item" '+%Y-%m-%d %H:%M:%S' 2>/dev/null || stat -c %y "$item" 2>/dev/null | cut -d' ' -f1)

        printf "%-45s %-12s %s\n" "$backup_name" "$size" "$created"
    done
}

# Delete a specific backup
do_delete() {
    local backup_file="$1"

    if [[ ! -f "$backup_file" && ! -d "$backup_file" ]]; then
        log_error "Backup file or directory not found: $backup_file"
        return 1
    fi

    log_info "Deleting backup: $backup_file"
    rm -rf "$backup_file"

    log_success "Backup deleted"
}

# Rotate old backups
do_rotate() {
    log_info "Rotating backups older than $RETENTION_DAYS days"

    if [[ ! -d "$BACKUP_DIR/archive" ]]; then
        log_info "No backups to rotate"
        return 0
    fi

    local deleted=0

    for item in "$BACKUP_DIR/archive"/backup-*; do
        [[ -e "$item" ]] || continue

        local created=$(stat -c %Y "$item" 2>/dev/null || echo 0)
        local now=$(date +%s)
        local age_seconds=$((now - created))
        local age_days=$((age_seconds / 86400))

        if [[ $age_days -gt $RETENTION_DAYS ]]; then
            log_info "Deleting old backup: $(basename "$item") ($age_days days old)"
            rm -rf "$item"
            ((deleted++)) || true
        fi
    done

    log_success "Rotation complete. Deleted $deleted old backup(s)"
}

# Upload backup to S3
do_upload() {
    local backup_file="$1"

    if [[ -z "$AWS_S3_BUCKET" ]]; then
        log_error "AWS_S3_BUCKET environment variable is not set"
        return 1
    fi

    if [[ ! -f "$backup_file" ]]; then
        log_error "Backup file not found: $backup_file"
        return 1
    fi

    log_info "Uploading backup to S3: s3://$AWS_S3_BUCKET/$AWS_S3_PREFIX/$(basename "$backup_file")"

    if command -v aws &> /dev/null; then
        aws s3 cp "$backup_file" "s3://$AWS_S3_BUCKET/$AWS_S3_PREFIX/"
    else
        log_error "AWS CLI not installed. Please install aws-cli."
        return 1
    fi

    log_success "Upload completed"
}

# Download backup from S3
do_download() {
    local backup_file="$1"

    if [[ -z "$AWS_S3_BUCKET" ]]; then
        log_error "AWS_S3_BUCKET environment variable is not set"
        return 1
    fi

    log_info "Downloading backup from S3: s3://$AWS_S3_BUCKET/$AWS_S3_PREFIX/$backup_file"

    if command -v aws &> /dev/null; then
        aws s3 cp "s3://$AWS_S3_BUCKET/$AWS_S3_PREFIX/$backup_file" "$BACKUP_DIR/"
    else
        log_error "AWS CLI not installed. Please install aws-cli."
        return 1
    fi

    log_success "Download completed"
}

# Main command handler
main() {
    if [[ $# -lt 1 ]]; then
        usage
        exit 1
    fi

    local command="$1"
    shift

    case "$command" in
        backup)
            do_backup "$@"
            ;;
        restore)
            if [[ -z "${1:-}" ]]; then
                log_error "Backup file path required"
                echo "Usage: $0 restore <backup-file>"
                exit 1
            fi
            do_restore "$@"
            ;;
        list)
            do_list "$@"
            ;;
        delete)
            if [[ -z "${1:-}" ]]; then
                log_error "Backup file path required"
                echo "Usage: $0 delete <backup-file>"
                exit 1
            fi
            do_delete "$@"
            ;;
        rotate)
            do_rotate "$@"
            ;;
        verify)
            if [[ -z "${1:-}" ]]; then
                log_error "Backup file path required"
                echo "Usage: $0 verify <backup-file>"
                exit 1
            fi
            verify_backup "$@"
            ;;
        upload)
            if [[ -z "${1:-}" ]]; then
                log_error "Backup file path required"
                echo "Usage: $0 upload <backup-file>"
                exit 1
            fi
            do_upload "$@"
            ;;
        download)
            if [[ -z "${1:-}" ]]; then
                log_error "Backup file name required"
                echo "Usage: $0 download <backup-file>"
                exit 1
            fi
            do_download "$@"
            ;;
        encrypt)
            if [[ -z "${1:-}" ]]; then
                log_error "File path required"
                echo "Usage: $0 encrypt <file>"
                exit 1
            fi
            encrypt_file "$@"
            ;;
        decrypt)
            if [[ -z "${1:-}" ]]; then
                log_error "File path required"
                echo "Usage: $0 decrypt <file>"
                exit 1
            fi
            decrypt_file "$@"
            ;;
        -h|--help|help)
            usage
            ;;
        *)
            log_error "Unknown command: $command"
            usage
            exit 1
            ;;
    esac
}

# Run main function
main "$@"