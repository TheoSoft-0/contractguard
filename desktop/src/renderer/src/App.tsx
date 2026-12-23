import type {} from '../../preload/index.d'
import { useEffect, useState } from 'react'

type Section =
  'Dashboard' | 'Data contracts' | 'Data quality' | 'Analytics' | 'AI assistant' | 'Settings'

const navigationItems: Section[] = [
  'Dashboard',
  'Data contracts',
  'Data quality',
  'Analytics',
  'AI assistant',
  'Settings'
]

const pageDescriptions: Record<Section, string> = {
  Dashboard: 'Monitor the ContractGuard project and its components.',
  'Data contracts': 'Inspect the registered data contracts and their versions.',
  'Data quality': 'Inspect validation results and data quality reports.',
  Analytics: 'View the analytical operations approved by ContractGuard.',
  'AI assistant': 'Interact with the local ContractGuard AI agent.',
  Settings: 'Check local service and AI model availability.'
}

function Dashboard(): React.JSX.Element {
  const [backendHealth, setBackendHealth] = useState<BackendHealthResult | null>(null)
  const [modelHealth, setModelHealth] = useState<ModelHealthResult | null>(null)
  const [isCheckingModel, setIsCheckingModel] = useState(true)
  const [isCheckingBackend, setIsCheckingBackend] = useState(true)

  useEffect(() => {
    let isActive = true

    const checkBackend = async (): Promise<void> => {
      try {
        const result = await window.api.getBackendHealth()

        if (isActive) {
          setBackendHealth(result)
        }
      } catch (error) {
        if (isActive) {
          setBackendHealth({
            ok: false,
            message: error instanceof Error ? error.message : 'Unknown error'
          })
        }
      } finally {
        if (isActive) {
          setIsCheckingBackend(false)
        }
      }
    }

    void checkBackend()

    return () => {
      isActive = false
    }
  }, [])
  useEffect(() => {
    let isActive = true

    const checkModel = async (): Promise<void> => {
      try {
        const result = await window.api.getModelHealth()

        if (isActive) {
          setModelHealth(result)
        }
      } catch (error) {
        if (isActive) {
          setModelHealth({
            ok: false,
            message: error instanceof Error ? error.message : 'Unknown error'
          })
        }
      } finally {
        if (isActive) {
          setIsCheckingModel(false)
        }
      }
    }

    void checkModel()

    return () => {
      isActive = false
    }
  }, [])
  return (
    <>
      <div className="stats-grid">
        <article className="stat-card">
          <span className="stat-label">Data contracts</span>
          <strong className="stat-value">2</strong>
          <span className="stat-note">Orders and Customers</span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Backend integration</span>
          <strong className="stat-value">
            {isCheckingBackend ? 'Checking...' : backendHealth?.ok ? 'Connected' : 'Unavailable'}
          </strong>

          <span className="stat-note">
            {isCheckingBackend
              ? 'Checking local backend API'
              : backendHealth?.ok
                ? `${backendHealth.data.service} is responding`
                : backendHealth && !backendHealth.ok
                  ? backendHealth.message
                  : 'No response received from the backend'}
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Local AI model</span>
          <strong className="stat-value">
            {isCheckingModel
              ? 'Checking...'
              : modelHealth?.ok
                ? modelHealth.data.available
                  ? 'Available'
                  : 'Not installed'
                : 'Unavailable'}
          </strong>
          <span className="stat-note">
            {isCheckingModel
              ? 'Checking local Ollama model'
              : modelHealth?.ok
                ? modelHealth.data.message
                : (modelHealth?.message ?? 'No response received from Ollama')}
          </span>
        </article>
      </div>

      <div className="dashboard-grid">
        <section className="content-card">
          <div className="card-heading">
            <div>
              <h2>Registered data contracts</h2>
              <p>Contracts currently defined in the project.</p>
            </div>
            <span className="count-label">2 contracts</span>
          </div>

          <div className="contract-row">
            <div className="contract-info">
              <strong>Orders</strong>
              <span>contractguard-orders</span>
            </div>
            <span className="version-label">v1.0.0</span>
            <span className="status-label">Draft</span>
          </div>

          <div className="contract-row">
            <div className="contract-info">
              <strong>Customers</strong>
              <span>contractguard-customers</span>
            </div>
            <span className="version-label">v1.0.0</span>
            <span className="status-label">Draft</span>
          </div>
        </section>

        <section className="content-card">
          <div className="card-heading">
            <div>
              <h2>Project components</h2>
              <p>Implementation status.</p>
            </div>
          </div>

          <div className="component-row">
            <span>Backend API</span>
            <span className="component-status implemented">Implemented</span>
          </div>

          <div className="component-row">
            <span>MCP server</span>
            <span className="component-status implemented">Implemented</span>
          </div>

          <div className="component-row">
            <span>AI agent</span>
            <span className="component-status implemented">Implemented</span>
          </div>

          <div className="component-row">
            <span>Desktop interface</span>
            <span className="component-status in-progress">In progress</span>
          </div>
        </section>
      </div>

      <div className="information-panel">
        <strong>Desktop integration status</strong>
        <p>
          {isCheckingBackend
            ? 'Checking the backend connection.'
            : backendHealth?.ok
              ? `Connected to ${backendHealth.data.service}. Health status: ${backendHealth.data.status}.`
              : backendHealth && !backendHealth.ok
                ? `Backend connection failed: ${backendHealth.message}`
                : 'No response received from the backend.'}
        </p>
      </div>
    </>
  )
}

function DataContractsPanel(): React.JSX.Element {
  const [result, setResult] = useState<ContractsResult | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [selectedContractId, setSelectedContractId] = useState<string | null>(null)

  useEffect(() => {
    let isActive = true

    const loadContracts = async (): Promise<void> => {
      try {
        const response = await window.api.getContracts()

        if (isActive) {
          setResult(response)
        }
      } catch (error) {
        if (isActive) {
          setResult({
            ok: false,
            message: error instanceof Error ? error.message : 'Unknown error'
          })
        }
      } finally {
        if (isActive) {
          setIsLoading(false)
        }
      }
    }

    void loadContracts()

    return () => {
      isActive = false
    }
  }, [])

  const contractsData = result?.ok ? result.data : null
  const errorMessage = result && !result.ok ? result.message : null

  const selectedContract =
    contractsData?.contracts.find((contract) => contract.contract_id === selectedContractId) ??
    contractsData?.contracts[0] ??
    null

  return (
    <section className="content-card section-placeholder">
      <div className="card-heading">
        <div>
          <h2>Registered data contracts</h2>
          <p>Select a data product to inspect its contract and fields.</p>
        </div>

        <span className="count-label">
          {contractsData ? `${contractsData.count} contracts` : 'Contracts'}
        </span>
      </div>

      {isLoading ? (
        <p>Loading contracts...</p>
      ) : errorMessage ? (
        <p>Could not retrieve contracts: {errorMessage}</p>
      ) : contractsData ? (
        <>
          <div className="placeholder-items">
            <div className="placeholder-item">Total contracts: {contractsData.count}</div>

            <div className="placeholder-item">Valid contracts: {contractsData.valid_count}</div>

            <div className="placeholder-item">Invalid contracts: {contractsData.invalid_count}</div>
          </div>

          <div className="contract-selector-list">
            {contractsData.contracts.map((contract) => (
              <button
                key={contract.contract_id}
                type="button"
                className="contract-selector-button"
                aria-pressed={selectedContract?.contract_id === contract.contract_id}
                onClick={() => setSelectedContractId(contract.contract_id)}
              >
                <strong>{contract.name}</strong>
                <span>{contract.contract_id}</span>
                <span>v{contract.version}</span>
              </button>
            ))}
          </div>

          {selectedContract && (
            <div className="contract-detail">
              <div className="contract-detail-heading">
                <div>
                  <h3>{selectedContract.name}</h3>
                  <p>{selectedContract.contract_id}</p>
                </div>

                <div className="contract-detail-status">
                  <span className="version-label">Contract v{selectedContract.version}</span>

                  <span className="status-label">
                    {selectedContract.valid ? 'Valid' : 'Invalid'}
                  </span>
                </div>
              </div>

              <p className="contract-api-version">
                ODCS specification version: {selectedContract.api_version}
              </p>

              {selectedContract.description && (
                <div className="contract-description">
                  {selectedContract.description.purpose && (
                    <p>
                      <strong>Purpose:</strong> {selectedContract.description.purpose}
                    </p>
                  )}

                  {selectedContract.description.usage && (
                    <p>
                      <strong>Usage:</strong> {selectedContract.description.usage}
                    </p>
                  )}

                  {selectedContract.description.limitations && (
                    <p>
                      <strong>Limitations:</strong> {selectedContract.description.limitations}
                    </p>
                  )}
                </div>
              )}

              {selectedContract.issues.length > 0 && (
                <div className="contract-issues">
                  <strong>Validation issues</strong>

                  {selectedContract.issues.map((issue, index) => (
                    <div key={`${issue.path}-${index}`}>
                      <span>{issue.path}</span>
                      <p>{issue.message}</p>
                    </div>
                  ))}
                </div>
              )}

              <div className="contract-fields-section">
                <div className="card-heading">
                  <div>
                    <h3>Field definitions</h3>
                    <p>{selectedContract.fields.length} fields defined by this contract.</p>
                  </div>
                </div>

                {selectedContract.fields.length > 0 ? (
                  <div className="contract-fields-table-wrapper">
                    <table className="contract-fields-table">
                      <thead>
                        <tr>
                          <th>Field</th>
                          <th>Logical type</th>
                          <th>Physical type</th>
                          <th>Required</th>
                          <th>Description</th>
                          <th>Additional rules</th>
                        </tr>
                      </thead>

                      <tbody>
                        {selectedContract.fields.map((field) => (
                          <tr key={field.id}>
                            <td>
                              <strong>{field.name}</strong>
                            </td>

                            <td>{field.logical_type ?? 'Not specified'}</td>

                            <td>{field.physical_type ?? 'Not specified'}</td>

                            <td>{field.required ? 'Yes' : 'No'}</td>

                            <td>{field.description ?? 'No description provided.'}</td>

                            <td>
                              {field.unique && <p>Unique</p>}

                              {field.primary_key && <p>Primary key</p>}

                              {field.allowed_values.length > 0 && (
                                <p>Allowed values: {field.allowed_values.join(', ')}</p>
                              )}

                              {field.relationships.map((relationship, index) => (
                                <p key={`${relationship.target}-${index}`}>
                                  {relationship.type}: {relationship.target}
                                </p>
                              ))}

                              {field.logical_type_options.timezone !== null && (
                                <p>
                                  Timezone:{' '}
                                  {field.logical_type_options.timezone ? 'Enabled' : 'Disabled'}
                                </p>
                              )}

                              {field.logical_type_options.default_timezone !== null && (
                                <p>
                                  Default timezone: {field.logical_type_options.default_timezone}
                                </p>
                              )}

                              {field.logical_type_options.format !== null && (
                                <p>Timestamp format: {field.logical_type_options.format}</p>
                              )}

                              {field.logical_type_options.minimum !== null && (
                                <p>Minimum value: {field.logical_type_options.minimum}</p>
                              )}

                              {!field.unique &&
                                !field.primary_key &&
                                field.allowed_values.length === 0 &&
                                field.relationships.length === 0 &&
                                field.logical_type_options.timezone === null &&
                                field.logical_type_options.default_timezone === null &&
                                field.logical_type_options.format === null &&
                                field.logical_type_options.minimum === null && (
                                  <span>None specified</span>
                                )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p>No field definitions are available for this contract.</p>
                )}
              </div>
            </div>
          )}
        </>
      ) : (
        <p>No contract information was received.</p>
      )}
    </section>
  )
}

function DataQualityPanel(): React.JSX.Element {
  const [result, setResult] = useState<QualityReportsResult | null>(null)

  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let isActive = true

    const loadQualityReports = async (): Promise<void> => {
      try {
        const response = await window.api.getQualityReports()

        if (isActive) {
          setResult(response)
        }
      } catch (error) {
        if (isActive) {
          setResult({
            ok: false,
            message: error instanceof Error ? error.message : 'Unknown error'
          })
        }
      } finally {
        if (isActive) {
          setIsLoading(false)
        }
      }
    }

    void loadQualityReports()

    return () => {
      isActive = false
    }
  }, [])

  const reportData = result?.ok ? result.data : null

  const errorMessage = result && !result.ok ? result.message : null

  return (
    <section className="content-card section-placeholder">
      <div className="card-heading">
        <div>
          <h2>Data quality reports</h2>
          <p>Validation results retrieved from the backend.</p>
        </div>
      </div>

      {isLoading ? (
        <p>Loading quality reports...</p>
      ) : errorMessage ? (
        <p>Could not retrieve quality reports: {errorMessage}</p>
      ) : reportData?.status === 'not_generated' ? (
        <p>No quality reports have been generated yet.</p>
      ) : reportData ? (
        <div className="placeholder-items">
          {reportData.datasets.map((dataset) => (
            <div className="placeholder-item" key={dataset.dataset}>
              <h3>{dataset.dataset}</h3>

              <p>Contract: {dataset.contract_id}</p>

              <p>Contract version: {dataset.contract_version}</p>

              <p>Records examined: {dataset.records_examined}</p>

              <p>Records accepted: {dataset.records_accepted}</p>

              <p>Records rejected: {dataset.records_rejected}</p>

              <p>Acceptance rate: {dataset.acceptance_rate_percent}%</p>

              <p>Rejection rate: {dataset.rejection_rate_percent}%</p>

              <p>Parquet file: {dataset.parquet_exists ? 'Available' : 'Missing'}</p>
            </div>
          ))}
        </div>
      ) : (
        <p>No quality report information was received.</p>
      )}
    </section>
  )
}
function AnalyticsPanel(): React.JSX.Element {
  const [result, setResult] = useState<PaidOrderSummaryResult | null>(null)

  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let isActive = true

    const loadAnalytics = async (): Promise<void> => {
      try {
        const response = await window.api.getPaidOrderSummary()

        if (isActive) {
          setResult(response)
        }
      } catch (error) {
        if (isActive) {
          setResult({
            ok: false,
            message: error instanceof Error ? error.message : 'Unknown error'
          })
        }
      } finally {
        if (isActive) {
          setIsLoading(false)
        }
      }
    }

    void loadAnalytics()

    return () => {
      isActive = false
    }
  }, [])

  const analyticsData = result?.ok ? result.data : null

  const errorMessage = result && !result.ok ? result.message : null

  const formatDkk = (value: string): string => {
    const amount = Number(value)

    if (!Number.isFinite(amount)) {
      return `${value} DKK`
    }

    return `${new Intl.NumberFormat('da-DK', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    }).format(amount)} DKK`
  }

  return (
    <section className="content-card section-placeholder">
      <div className="card-heading">
        <div>
          <h2>Paid order summary</h2>
          <p>Financial metrics retrieved from approved backend analytics.</p>
        </div>
      </div>

      {isLoading ? (
        <p>Loading analytics...</p>
      ) : errorMessage ? (
        <p>Could not retrieve analytics: {errorMessage}</p>
      ) : analyticsData ? (
        <>
          {analyticsData.rows.length === 0 ? (
            <p>The backend returned no analytics results.</p>
          ) : (
            analyticsData.rows.map((row, index) => (
              <div className="stats-grid" key={index}>
                <article className="stat-card">
                  <span className="stat-label">Total paid revenue</span>
                  <strong className="stat-value">{formatDkk(row.paid_revenue_dkk)}</strong>
                </article>

                <article className="stat-card">
                  <span className="stat-label">Paid orders</span>
                  <strong className="stat-value">{row.paid_order_count}</strong>
                </article>

                <article className="stat-card">
                  <span className="stat-label">Average paid order value</span>
                  <strong className="stat-value">
                    {formatDkk(row.average_paid_order_value_dkk)}
                  </strong>
                </article>
              </div>
            ))
          )}

          <section className="information-panel">
            <strong>Metric definition</strong>
            <p>{analyticsData.metric_definition}</p>
          </section>

          <section className="content-card">
            <h2>Governance information</h2>

            <p>Policy: {analyticsData.policy_id}</p>

            <p>Policy version: {analyticsData.policy_version}</p>

            <h3>Contracts used</h3>

            {analyticsData.contracts_used.map((contract) => (
              <div className="contract-row" key={contract.contract_id}>
                <div className="contract-info">
                  <strong>{contract.dataset}</strong>
                  <span>{contract.contract_id}</span>
                </div>

                <span className="version-label">v{contract.contract_version}</span>
              </div>
            ))}
          </section>
        </>
      ) : (
        <p>No analytics information was received.</p>
      )}
    </section>
  )
}
type ChatMessage = {
  role: 'user' | 'assistant'
  content: string
  activity?: AgentActivityRecord[]
}
function formatActivityField(field: string): string {
  return field.replaceAll('_', ' ').replace(/\b\w/g, (character) => character.toUpperCase())
}

function AgentActivityPanel({
  activity
}: {
  activity: AgentActivityRecord[]
}): React.JSX.Element | null {
  if (activity.length === 0) {
    return null
  }

  return (
    <section className="agent-activity">
      <div className="agent-activity-heading">
        <strong>Agent activity</strong>
        <span>{activity.length} tool calls</span>
      </div>

      {activity.map((record, index) => {
        const result = record.result

        const scalarFields = result
          ? Object.entries(result).filter(
              ([field, value]) =>
                field !== 'status' &&
                field !== 'metric_definition' &&
                (value === null || typeof value !== 'object')
            )
          : []

        return (
          <article className="agent-activity-card" key={`${record.tool_name}-${index}`}>
            <div className="agent-activity-top">
              <strong>{record.tool_name}</strong>

              <span className={`activity-outcome ${record.outcome}`}>
                {formatActivityField(record.outcome)}
              </span>
            </div>

            <div className="activity-section">
              <strong>Arguments</strong>

              {Object.entries(record.arguments).length === 0 ? (
                <p>No arguments.</p>
              ) : (
                Object.entries(record.arguments).map(([field, value]) => (
                  <div className="activity-detail-row" key={field}>
                    <span>{formatActivityField(field)}</span>
                    <code>{value}</code>
                  </div>
                ))
              )}
            </div>

            {result && (
              <>
                {result.metric_definition && (
                  <div className="activity-section">
                    <strong>Metric definition</strong>
                    <p>{result.metric_definition}</p>
                  </div>
                )}

                {scalarFields.length > 0 && (
                  <div className="activity-section">
                    <strong>Result details</strong>

                    {scalarFields.map(([field, value]) => (
                      <div className="activity-detail-row" key={field}>
                        <span>{formatActivityField(field)}</span>
                        <span>{value === null ? '—' : String(value)}</span>
                      </div>
                    ))}
                  </div>
                )}

                {result.rows && result.rows.length > 0 && (
                  <div className="activity-section">
                    <strong>Returned aggregate results</strong>

                    {result.rows.map((row, rowIndex) => (
                      <div className="activity-result-row" key={rowIndex}>
                        {Object.entries(row).map(([field, value]) => (
                          <div className="activity-detail-row" key={field}>
                            <span>{formatActivityField(field)}</span>
                            <strong>{value === null ? '—' : String(value)}</strong>
                          </div>
                        ))}
                      </div>
                    ))}
                  </div>
                )}

                {result.contracts_used && result.contracts_used.length > 0 && (
                  <div className="activity-section">
                    <strong>Contracts used</strong>

                    {result.contracts_used.map((contract, contractIndex) => (
                      <div className="activity-detail-row" key={contractIndex}>
                        <span>{contract.dataset ?? contract.contract_id}</span>
                        <code>v{contract.contract_version}</code>
                      </div>
                    ))}
                  </div>
                )}

                {result.policy_decisions && result.policy_decisions.length > 0 && (
                  <div className="activity-section">
                    <strong>Policy decisions</strong>

                    {result.policy_decisions.map((decision, decisionIndex) => (
                      <div className="activity-policy-decision" key={decisionIndex}>
                        <span className={decision.allowed ? 'policy-allowed' : 'policy-denied'}>
                          {decision.allowed ? 'Allowed' : 'Denied'}
                        </span>

                        {decision.reason && <p>{decision.reason}</p>}

                        <small>
                          {decision.policy_id}
                          {decision.policy_version && ` · v${decision.policy_version}`}
                        </small>
                      </div>
                    ))}
                  </div>
                )}

                {result.products && result.products.length > 0 && (
                  <div className="activity-section">
                    <strong>Registered data products</strong>

                    {result.products.map((product, productIndex) => (
                      <div className="activity-detail-row" key={productIndex}>
                        <span>{product.name ?? product.contract_id}</span>
                        <span>{product.valid ? 'Valid' : 'Invalid'}</span>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
          </article>
        )
      })}
    </section>
  )
}
function AIAssistantPanel(): React.JSX.Element {
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [isSending, setIsSending] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const sendQuestion = async (): Promise<void> => {
    const trimmedQuestion = question.trim()

    if (!trimmedQuestion || isSending) {
      return
    }

    setQuestion('')
    setErrorMessage(null)

    setMessages((current) => [
      ...current,
      {
        role: 'user',
        content: trimmedQuestion
      }
    ])

    setIsSending(true)

    try {
      const result = await window.api.chatWithAgent(trimmedQuestion)

      if (result.ok) {
        setMessages((current) => [
          ...current,
          {
            role: 'assistant',
            content: result.data.answer,
            activity: result.data.activity
          }
        ])
      } else {
        setErrorMessage(result.message)
      }
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Unknown error')
    } finally {
      setIsSending(false)
    }
  }

  return (
    <section className="content-card section-placeholder">
      <div className="card-heading">
        <div>
          <h2>ContractGuard AI Analyst</h2>
          <p>Ask questions about approved datasets, data quality, and business analytics.</p>
        </div>
      </div>

      <div className="placeholder-items" aria-live="polite">
        {messages.length === 0 ? (
          <p>No messages yet. Enter a question below.</p>
        ) : (
          messages.map((message, index) => (
            <div className="placeholder-item" key={`${message.role}-${index}`}>
              <strong>{message.role === 'user' ? 'You' : 'ContractGuard'}</strong>

              <p style={{ whiteSpace: 'pre-wrap' }}>{message.content}</p>

              {message.role === 'assistant' && message.activity && (
                <AgentActivityPanel activity={message.activity} />
              )}
            </div>
          ))
        )}

        {isSending && <p>ContractGuard is processing your question...</p>}

        {errorMessage && <p role="alert">Request failed: {errorMessage}</p>}
      </div>

      <form
        onSubmit={(event) => {
          event.preventDefault()
          void sendQuestion()
        }}
      >
        <label htmlFor="agent-question">Your question</label>

        <textarea
          id="agent-question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Enter your question..."
          rows={4}
          maxLength={4000}
          disabled={isSending}
        />

        <button type="submit" disabled={!question.trim() || isSending}>
          {isSending ? 'Processing...' : 'Send question'}
        </button>
      </form>
    </section>
  )
}
function SettingsPanel(): React.JSX.Element {
  const [backendHealth, setBackendHealth] = useState<BackendHealthResult | null>(null)
  const [modelHealth, setModelHealth] = useState<ModelHealthResult | null>(null)
  const [isChecking, setIsChecking] = useState(true)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let isActive = true

    const checkAvailability = async (): Promise<void> => {
      setIsChecking(true)

      const [backendResult, modelResult] = await Promise.all([
        window.api.getBackendHealth().catch((error: unknown): BackendHealthResult => ({
          ok: false,
          message: error instanceof Error ? error.message : 'Unknown error'
        })),
        window.api.getModelHealth().catch((error: unknown): ModelHealthResult => ({
          ok: false,
          message: error instanceof Error ? error.message : 'Unknown error'
        }))
      ])

      if (!isActive) return

      setBackendHealth(backendResult)
      setModelHealth(modelResult)
      setIsChecking(false)
    }

    void checkAvailability()

    return () => {
      isActive = false
    }
  }, [refreshKey])

  const backendStatus = isChecking ? 'Checking' : backendHealth?.ok ? 'Available' : 'Unavailable'

  const modelStatus = isChecking
    ? 'Checking'
    : modelHealth?.ok
      ? modelHealth.data.available
        ? 'Available'
        : 'Not installed'
      : 'Unavailable'

  return (
    <>
      <div className="dashboard-grid">
        <section className="content-card">
          <div className="card-heading">
            <div>
              <h2>Backend API</h2>
              <p>Connection to the local ContractGuard backend.</p>
            </div>

            <span
              className={`settings-status ${
                isChecking ? 'checking' : backendHealth?.ok ? 'available' : 'unavailable'
              }`}
            >
              {backendStatus}
            </span>
          </div>

          <div className="component-row">
            <span>Service</span>
            <span>ContractGuard API</span>
          </div>

          <div className="component-row">
            <span>Address</span>
            <span>127.0.0.1:8000</span>
          </div>

          <p className="settings-message" aria-live="polite">
            {isChecking
              ? 'Checking backend availability...'
              : backendHealth?.ok
                ? `${backendHealth.data.service} is responding.`
                : (backendHealth?.message ?? 'No backend response received.')}
          </p>
        </section>

        <section className="content-card">
          <div className="card-heading">
            <div>
              <h2>Local AI model</h2>
              <p>Connection to the locally installed Ollama model.</p>
            </div>

            <span
              className={`settings-status ${
                isChecking
                  ? 'checking'
                  : modelHealth?.ok && modelHealth.data.available
                    ? 'available'
                    : 'unavailable'
              }`}
            >
              {modelStatus}
            </span>
          </div>

          <div className="component-row">
            <span>Model</span>
            <span>qwen3:4b-instruct</span>
          </div>

          <div className="component-row">
            <span>Runtime</span>
            <span>Ollama</span>
          </div>

          <div className="component-row">
            <span>Address</span>
            <span>127.0.0.1:11434</span>
          </div>

          <p className="settings-message" aria-live="polite">
            {isChecking
              ? 'Checking model availability...'
              : modelHealth?.ok
                ? modelHealth.data.message
                : (modelHealth?.message ?? 'No model response received.')}
          </p>
        </section>
      </div>

      <div className="settings-actions">
        <button
          type="button"
          onClick={() => setRefreshKey((current) => current + 1)}
          disabled={isChecking}
        >
          {isChecking ? 'Checking...' : 'Check availability again'}
        </button>
      </div>
    </>
  )
}
function SectionPlaceholder({ section }: { section: Section }): React.JSX.Element {
  if (section === 'Dashboard') {
    return <Dashboard />
  }

  if (section === 'Data contracts') {
    return <DataContractsPanel />
  }

  if (section === 'Data quality') {
    return <DataQualityPanel />
  }

  if (section === 'Analytics') {
    return <AnalyticsPanel />
  }

  if (section === 'AI assistant') {
    return <AIAssistantPanel />
  }
  if (section === 'Settings') {
    return <SettingsPanel />
  }
  const unreachableSection: never = section
  return unreachableSection
}

function App(): React.JSX.Element {
  const [activeSection, setActiveSection] = useState<Section>('Dashboard')

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">CG</div>
          <div>
            <strong>ContractGuard</strong>
            <span>DATA GOVERNANCE</span>
          </div>
        </div>

        <div className="navigation-label">WORKSPACE</div>

        <nav className="navigation">
          {navigationItems.map((item) => (
            <button
              type="button"
              key={item}
              className={`nav-item ${activeSection === item ? 'active' : ''}`}
              onClick={() => setActiveSection(item)}
            >
              <span className="nav-marker" aria-hidden="true" />
              {item}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <span>LOCAL PROJECT</span>
          <strong>ContractGuard</strong>
          <small>Desktop application</small>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <span>ContractGuard / Workspace</span>
          <span className="workspace-indicator">
            <span className="indicator-dot" />
            LOCAL WORKSPACE
          </span>
        </header>

        <section className="page-content">
          <div className="page-heading">
            <div>
              <span className="eyebrow">PROJECT CONSOLE</span>
              <h1 id="page-title">{activeSection}</h1>
              <p>{pageDescriptions[activeSection]}</p>
            </div>
          </div>

          <SectionPlaceholder section={activeSection} />
        </section>
      </main>
    </div>
  )
}

export default App
