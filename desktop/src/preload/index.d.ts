import { ElectronAPI } from '@electron-toolkit/preload'

declare global {
  interface BackendHealthData {
    status: string
    service: string
  }
  interface ModelHealthData {
    model: string
    available: boolean
    message: string
  }

  type ModelHealthResult =
    | {
        ok: true
        data: ModelHealthData
      }
    | {
        ok: false
        message: string
      }
  type BackendHealthResult =
    | {
        ok: true
        data: BackendHealthData
      }
    | {
        ok: false
        message: string
      }

  interface ContractIssue {
    path: string
    message: string
  }

  interface ContractDescription {
    purpose?: string
    usage?: string
    limitations?: string
  }

  interface ContractFieldRelationship {
    type: string
    target: string
  }
  interface ContractFieldLogicalTypeOptions {
    timezone: boolean | null
    default_timezone: string | null
    format: string | null
    minimum: number | null
  }
  interface ContractField {
    id: string
    name: string
    logical_type: string | null
    physical_type: string | null
    required: boolean
    unique: boolean
    primary_key: boolean
    description: string | null
    allowed_values: string[]
    relationships: ContractFieldRelationship[]
    logical_type_options: ContractFieldLogicalTypeOptions
  }

  interface ContractSummary {
    contract_id: string
    name: string
    version: string
    api_version: string
    description: ContractDescription | null
    fields: ContractField[]
    valid: boolean
    issues: ContractIssue[]
  }

  interface ContractsData {
    count: number
    valid_count: number
    invalid_count: number
    contracts: ContractSummary[]
  }

  type ContractsResult =
    | {
        ok: true
        data: ContractsData
      }
    | {
        ok: false
        message: string
      }
  interface QualityDatasetReport {
    dataset: string
    contract_id: string
    contract_version: string
    records_examined: number
    records_accepted: number
    records_rejected: number
    acceptance_rate_percent: number
    rejection_rate_percent: number
    parquet_exists: boolean
  }

  interface QualityReportsData {
    status: 'available' | 'not_generated'
    datasets: QualityDatasetReport[]
  }

  type QualityReportsResult =
    | {
        ok: true
        data: QualityReportsData
      }
    | {
        ok: false
        message: string
      }
  interface PaidOrderSummaryRow {
    paid_revenue_dkk: string
    paid_order_count: number
    average_paid_order_value_dkk: string
  }

  interface AnalyticsContractUsed {
    dataset: string
    contract_id: string
    contract_version: string
  }

  interface PaidOrderSummaryData {
    query_name: string
    metric_definition: string
    rows: PaidOrderSummaryRow[]
    contracts_used: AnalyticsContractUsed[]
    policy_id: string
    policy_version: string
  }

  type PaidOrderSummaryResult =
    | {
        ok: true
        data: PaidOrderSummaryData
      }
    | {
        ok: false
        message: string
      }
  interface AgentActivityPolicyDecision {
    allowed?: boolean
    reason?: string
    policy_id?: string
    policy_version?: string
  }

  interface AgentActivityContract {
    dataset?: string
    contract_id?: string
    contract_version?: string
  }

  interface AgentActivityRow {
    [field: string]: string | number | boolean | null
  }

  interface AgentActivityProduct {
    contract_id?: string
    name?: string
    version?: string
    api_version?: string
    valid?: boolean
    issues_count?: number
    description?: string
  }

  interface AgentActivityResult {
    status?: string
    query_name?: string
    metric_definition?: string
    rows?: AgentActivityRow[]
    contracts_used?: AgentActivityContract[]
    policy_id?: string
    policy_version?: string
    policy_decisions?: AgentActivityPolicyDecision[]
    dataset?: string
    contract_id?: string
    contract_version?: string
    records_examined?: number
    records_accepted?: number
    records_rejected?: number
    acceptance_rate_percent?: number
    rejection_rate_percent?: number
    parquet_exists?: boolean
    count?: number
    products?: AgentActivityProduct[]
    id?: string
    name?: string
    version?: string
    apiVersion?: string
    kind?: string
    description?: string
  }

  interface AgentActivityRecord {
    tool_name: string
    arguments: Record<string, string>
    outcome: 'pending' | 'success' | 'denied' | 'failed' | 'interrupted' | 'retried' | 'skipped'
    result: AgentActivityResult | null
  }

  interface AgentChatData {
    answer: string
    activity: AgentActivityRecord[]
  }

  type AgentChatResult =
    | {
        ok: true
        data: AgentChatData
      }
    | {
        ok: false
        message: string
      }
  interface ContractGuardAPI {
    getBackendHealth: () => Promise<BackendHealthResult>
    getModelHealth: () => Promise<ModelHealthResult>
    getContracts: () => Promise<ContractsResult>
    getQualityReports: () => Promise<QualityReportsResult>
    getPaidOrderSummary: () => Promise<PaidOrderSummaryResult>
    chatWithAgent: (question: string) => Promise<AgentChatResult>
  }

  interface Window {
    electron: ElectronAPI
    api: ContractGuardAPI
  }
}
