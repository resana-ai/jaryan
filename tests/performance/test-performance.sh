#!/bin/bash

# Jaryan Performance Testing with k6
#
# Tests search latency targets and other performance metrics.
# Uses k6 for load testing and performance validation.
#
# CI Gate T092: Execute performance testing (k6) for search latency targets
#
# Usage: ./test-performance.sh [command] [options]
#
# Commands:
#   run       Run performance tests
#   report    Generate performance report
#   setup     Setup k6 environment

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# Default configuration
API_URL="${API_URL:-http://localhost:9310}"
TEST_DURATION="${TEST_DURATION:-60s}"
VUS="${VUS:-10}"
RAMP_UP="${RAMP_UP:-10s}"
SEARCH_LATENCY_TARGET="${SEARCH_LATENCY_TARGET:-300}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if k6 is installed
check_k6() {
    if ! command -v k6 &> /dev/null; then
        log_error "k6 is not installed"
        log_info "Install with: brew install k6 (macOS) or apt-get install k6 (Ubuntu)"
        log_info "Or download from: https://k6.io/docs/getting-started/installation/"
        exit 1
    fi

    log_info "k6 version: $(k6 version)"
}

# Create k6 test script for search endpoint
create_search_test_script() {
    local output_file="${1:-/tmp/k6-search-test.js}"

    cat > "$output_file" << 'EOF'
import http from 'k6/http';
import { sleep, check } from 'k6';

const API_URL = __ENV.API_URL || 'http://localhost:9310';
const VUS = parseInt(__ENV.VUS || '10');
const DURATION = __ENV.TEST_DURATION || '60s';

export let options = {
    vus: VUS,
    duration: DURATION,
    thresholds: {
        'http_req_duration{name:search}': ['p(95)<300', 'p(99)<500'],
        'http_req_failed': ['rate<0.05'],
    },
};

export default function() {
    const endpoints = [
        '/v1/jobs?query=developer&locale=en',
        '/v1/jobs?query=designer&locale=fa',
        '/v1/jobs?query=engineer&locale=en&location=tehran',
        '/v1/jobs?query=manager&locale=fa&page=1&page_size=20',
        '/v1/jobs/search?query=full%20stack&locale=en',
    ];

    const endpoint = endpoints[Math.floor(Math.random() * endpoints.length)];

    const res = http.get(`${API_URL}${endpoint}`, {
        headers: {
            'Content-Type': 'application/json',
            'Accept-Language': endpoint.includes('locale=fa') ? 'fa-IR' : 'en-US',
        },
    });

    check(res, {
        'search status is 200': (r) => r.status === 200,
        'search response time < 300ms': (r) => r.timings.duration < 300,
        'search response time < 500ms': (r) => r.timings.duration < 500,
        'search has results': (r) => {
            try {
                const body = JSON.parse(r.body);
                return body.data && body.data.length > 0;
            } catch (e) {
                return false;
            }
        },
    });

    sleep(1);
}
EOF

    log_info "Search test script created: $output_file"
}

# Create k6 test script for API endpoints
create_api_test_script() {
    local output_file="${1:-/tmp/k6-api-test.js}"

    cat > "$output_file" << 'EOF'
import http from 'k6/http';
import { sleep, check } from 'k6';

const API_URL = __ENV.API_URL || 'http://localhost:9310';
const BASE_URL = __ENV.BASE_URL || 'http://localhost:3310';

export let options = {
    vus: 10,
    duration: '30s',
    thresholds: {
        'http_req_duration': ['p(95)<200', 'p(99)<500'],
        'http_req_failed': ['rate<0.05'],
    },
};

export default function() {
    // Test various API endpoints
    const endpoints = [
        { url: `${API_URL}/v1/jobs/search`, name: 'jobs_search' },
        { url: `${API_URL}/v1/jobs`, name: 'jobs_list' },
        { url: `${API_URL}/v1/alerts`, name: 'alerts' },
        { url: `${API_URL}/v1/ops/review/queue`, name: 'review_queue' },
        { url: `${BASE_URL}/`, name: 'home' },
        { url: `${BASE_URL}/jobs/search`, name: 'jobs_page' },
    ];

    const endpoint = endpoints[Math.floor(Math.random() * endpoints.length)];

    const res = http.get(endpoint.url, {
        headers: {
            'Content-Type': 'application/json',
        },
    });

    check(res, {
        `${endpoint.name} status is 200`: (r) => r.status === 200,
        `${endpoint.name} response time < 200ms`: (r) => r.timings.duration < 200,
        `${endpoint.name} response time < 500ms`: (r) => r.timings.duration < 500,
    });

    sleep(1);
}
EOF

    log_info "API test script created: $output_file"
}

# Run k6 tests
run_tests() {
    local test_type="${1:-search}"

    check_k6

    log_info "Running $test_type performance tests..."
    log_info "API URL: $API_URL"
    log_info "Duration: $TEST_DURATION"
    log_info "VUs: $VUS"

    # Create test script
    local test_script="/tmp/k6-${test_type}-test.js"
    if [[ "$test_type" == "search" ]]; then
        create_search_test_script "$test_script"
    else
        create_api_test_script "$test_script"
    fi

    # Run k6 tests
    k6 run \
        --env API_URL="$API_URL" \
        --env VUS="$VUS" \
        --env TEST_DURATION="$TEST_DURATION" \
        --out json=/tmp/k6-results.json \
        "$test_script"
}

# Generate performance report
generate_report() {
    local results_file="${1:-/tmp/k6-results.json}"
    local output_dir="${2:-test-results/performance}"

    if [[ ! -f "$results_file" ]]; then
        log_error "Results file not found: $results_file"
        return 1
    fi

    local output_path=$(dirname "$output_dir")
    mkdir -p "$output_path"

    # Calculate statistics from k6 results
    log_info "Generating performance report..."

    local report = {
        "timestamp": datetime.now().isoformat(),
        "api_url": "$API_URL",
        "vus": "$VUS",
        "duration": "$TEST_DURATION",
        "latency_target_ms": "$SEARCH_LATENCY_TARGET",
        "tests_passed": 0,
        "tests_failed": 0
    }

    # Analyze k6 results
    if command -v jq &> /dev/null; then
        local p95=$(cat "$results_file" | jq -r '.http_req_duration | select(. != null) | .p(95) // 0' 2>/dev/null || echo "0")
        local p99=$(cat "$results_file" | jq -r '.http_req_duration | select(. != null) | .p(99) // 0' 2>/dev/null || echo "0")
        local failure_rate=$(cat "$results_file" | jq -r '.http_req_failed | select(. != null) | .rate * 100 // 0' 2>/dev/null || echo "0")

        report["p95_ms"] = "$p95"
        report["p99_ms"] = "$p99"
        report["failure_rate_pct"] = "$failure_rate"

        # Check targets
        if (( $(echo "$p95 < $SEARCH_LATENCY_TARGET" | bc -l 2>/dev/null || echo "1") )); then
            report["latency_target_met"] = true
        else
            report["latency_target_met"] = false
        fi
    fi

    local report_file="$output_path/performance-report.json"
    echo "$report" | jq . > "$report_file"

    log_success "Performance report saved: $report_file"
}

# Main command handler
main() {
    case "${1:-run}" in
        "run")
            local test_type="${2:-search}"
            run_tests "$test_type"
            ;;
        "report")
            local results_file="${2:-/tmp/k6-results.json}"
            local output_dir="${3:-test-results/performance}"
            generate_report "$results_file" "$output_dir"
            ;;
        "setup")
            log_info "Checking k6 installation..."
            check_k6
            log_success "k6 is installed and ready to use"
            ;;
        "help"|-h|--help)
            echo "Jaryan Performance Testing with k6"
            echo ""
            echo "Usage: $0 [command] [options]"
            echo ""
            echo "Commands:"
            echo "  run [test-type]   Run performance tests (default: search)"
            echo "  report [file]     Generate performance report from results"
            echo "  setup             Setup k6 environment"
            echo "  help              Show this help message"
            echo ""
            echo "Environment Variables:"
            echo "  API_URL           API base URL (default: http://localhost:9310)"
            echo "  TEST_DURATION     Test duration (default: 60s)"
            echo "  VUS               Number of virtual users (default: 10)"
            echo "  SEARCH_LATENCY_TARGET  Search latency target in ms (default: 300)"
            echo ""
            echo "Examples:"
            echo "  $0 run search"
            echo "  $0 run api --env VUS=50"
            echo "  $0 report /path/to/results.json"
            ;;
        *)
            log_error "Unknown command: $1"
            echo "Use '$0 help' for usage information"
            exit 1
            ;;
    esac
}

# Run main function
main "$@"