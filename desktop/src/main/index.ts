import { app, shell, BrowserWindow, ipcMain } from 'electron'
import { join } from 'path'
import { electronApp, optimizer, is } from '@electron-toolkit/utils'
import icon from '../../resources/icon.png?asset'

function createWindow(): void {
  // Create the browser window.
  const mainWindow = new BrowserWindow({
    width: 900,
    height: 670,
    show: false,
    autoHideMenuBar: true,
    ...(process.platform === 'linux' ? { icon } : {}),
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      sandbox: false
    }
  })

  mainWindow.on('ready-to-show', () => {
    mainWindow.show()
  })

  mainWindow.webContents.setWindowOpenHandler((details) => {
    shell.openExternal(details.url)
    return { action: 'deny' }
  })

  // HMR for renderer base on electron-vite cli.
  // Load the remote URL for development or the local html file for production.
  if (is.dev && process.env['ELECTRON_RENDERER_URL']) {
    mainWindow.loadURL(process.env['ELECTRON_RENDERER_URL'])
  } else {
    mainWindow.loadFile(join(__dirname, '../renderer/index.html'))
  }
}

// This method will be called when Electron has finished
// initialization and is ready to create browser windows.
// Some APIs can only be used after this event occurs.
app.whenReady().then(() => {
  // Set app user model id for windows
  electronApp.setAppUserModelId('com.electron')

  // Default open or close DevTools by F12 in development
  // and ignore CommandOrControl + R in production.
  // see https://github.com/alex8088/electron-toolkit/tree/master/packages/utils
  app.on('browser-window-created', (_, window) => {
    optimizer.watchWindowShortcuts(window)
  })

  // IPC test
  ipcMain.on('ping', () => console.log('pong'))
  // Local Ollama model availability check
  ipcMain.handle('ollama:get-model-health', async () => {
    const modelName = 'qwen3:4b-instruct'

    try {
      const response = await fetch('http://127.0.0.1:11434/api/tags', {
        signal: AbortSignal.timeout(3000)
      })

      if (!response.ok) {
        return {
          ok: false,
          message: `Ollama returned HTTP ${response.status}.`
        }
      }

      const body: unknown = await response.json()

      if (
        typeof body !== 'object' ||
        body === null ||
        !('models' in body) ||
        !Array.isArray(body.models)
      ) {
        return {
          ok: false,
          message: 'Ollama returned invalid model information.'
        }
      }

      const modelInstalled = body.models.some(
        (model) =>
          typeof model === 'object' &&
          model !== null &&
          'name' in model &&
          typeof model.name === 'string' &&
          model.name === modelName
      )

      return {
        ok: true,
        data: {
          model: modelName,
          available: modelInstalled,
          message: modelInstalled
            ? 'Ollama is responding and the required model is installed.'
            : `The model is missing. Run: ollama pull ${modelName}`
        }
      }
    } catch {
      return {
        ok: false,
        message: 'Ollama is unavailable. Open Ollama and check its local service.'
      }
    }
  })
  // Backend health check
  ipcMain.handle('backend:get-health', async () => {
    try {
      const response = await fetch('http://127.0.0.1:8000/health', {
        signal: AbortSignal.timeout(3000)
      })

      if (!response.ok) {
        return {
          ok: false,
          message: `Backend returned HTTP ${response.status}`
        }
      }

      const body: unknown = await response.json()

      if (
        typeof body !== 'object' ||
        body === null ||
        !('status' in body) ||
        typeof body.status !== 'string' ||
        !('service' in body) ||
        typeof body.service !== 'string'
      ) {
        return {
          ok: false,
          message: 'Backend returned an invalid health response.'
        }
      }

      return {
        ok: true,
        data: {
          status: body.status,
          service: body.service
        }
      }
    } catch (error) {
      return {
        ok: false,
        message: error instanceof Error ? error.message : 'Unknown error'
      }
    }
  })

  // Retrieve registered data contracts
  ipcMain.handle('backend:get-contracts', async () => {
    try {
      const response = await fetch('http://127.0.0.1:8000/contracts', {
        signal: AbortSignal.timeout(3000)
      })

      if (!response.ok) {
        return {
          ok: false,
          message: `Backend returned HTTP ${response.status}`
        }
      }

      const body: unknown = await response.json()

      if (
        typeof body !== 'object' ||
        body === null ||
        !('count' in body) ||
        typeof body.count !== 'number' ||
        !('valid_count' in body) ||
        typeof body.valid_count !== 'number' ||
        !('invalid_count' in body) ||
        typeof body.invalid_count !== 'number' ||
        !('contracts' in body) ||
        !Array.isArray(body.contracts)
      ) {
        return {
          ok: false,
          message: 'Backend returned an invalid contracts response.'
        }
      }
      const isContractDescription = (value: unknown): value is ContractDescription | null => {
        if (value === null) {
          return true
        }

        if (typeof value !== 'object') {
          return false
        }

        const description = value as Record<string, unknown>

        return (
          (description.purpose === undefined || typeof description.purpose === 'string') &&
          (description.usage === undefined || typeof description.usage === 'string') &&
          (description.limitations === undefined || typeof description.limitations === 'string')
        )
      }
      const isContractFieldRelationship = (value: unknown): value is ContractFieldRelationship => {
        if (typeof value !== 'object' || value === null) {
          return false
        }

        return (
          'type' in value &&
          typeof value.type === 'string' &&
          'target' in value &&
          typeof value.target === 'string'
        )
      }
      const isContractFieldLogicalTypeOptions = (
        value: unknown
      ): value is ContractFieldLogicalTypeOptions => {
        if (typeof value !== 'object' || value === null) {
          return false
        }

        return (
          'timezone' in value &&
          (value.timezone === null || typeof value.timezone === 'boolean') &&
          'default_timezone' in value &&
          (value.default_timezone === null || typeof value.default_timezone === 'string') &&
          'format' in value &&
          (value.format === null || typeof value.format === 'string') &&
          'minimum' in value &&
          (value.minimum === null || typeof value.minimum === 'number')
        )
      }
      const isContractField = (value: unknown): value is ContractField => {
        if (typeof value !== 'object' || value === null) {
          return false
        }

        return (
          'id' in value &&
          typeof value.id === 'string' &&
          'name' in value &&
          typeof value.name === 'string' &&
          'logical_type' in value &&
          (value.logical_type === null || typeof value.logical_type === 'string') &&
          'physical_type' in value &&
          (value.physical_type === null || typeof value.physical_type === 'string') &&
          'required' in value &&
          typeof value.required === 'boolean' &&
          'unique' in value &&
          typeof value.unique === 'boolean' &&
          'primary_key' in value &&
          typeof value.primary_key === 'boolean' &&
          'description' in value &&
          (value.description === null || typeof value.description === 'string') &&
          'logical_type_options' in value &&
          isContractFieldLogicalTypeOptions(value.logical_type_options) &&
          'allowed_values' in value &&
          Array.isArray(value.allowed_values) &&
          value.allowed_values.every((item: unknown) => typeof item === 'string') &&
          'relationships' in value &&
          Array.isArray(value.relationships) &&
          value.relationships.every(isContractFieldRelationship)
        )
      }
      const contractsAreValid = body.contracts.every((contract: unknown) => {
        if (typeof contract !== 'object' || contract === null) {
          return false
        }

        return (
          'contract_id' in contract &&
          typeof contract.contract_id === 'string' &&
          'name' in contract &&
          typeof contract.name === 'string' &&
          'version' in contract &&
          typeof contract.version === 'string' &&
          'api_version' in contract &&
          typeof contract.api_version === 'string' &&
          'description' in contract &&
          isContractDescription(contract.description) &&
          'fields' in contract &&
          Array.isArray(contract.fields) &&
          contract.fields.every(isContractField) &&
          'valid' in contract &&
          typeof contract.valid === 'boolean' &&
          'issues' in contract &&
          Array.isArray(contract.issues) &&
          contract.issues.every((issue: unknown) => {
            if (typeof issue !== 'object' || issue === null) {
              return false
            }

            return (
              'path' in issue &&
              typeof issue.path === 'string' &&
              'message' in issue &&
              typeof issue.message === 'string'
            )
          })
        )
      })

      if (!contractsAreValid) {
        return {
          ok: false,
          message: 'Backend returned invalid contract information.'
        }
      }

      return {
        ok: true,
        data: {
          count: body.count,
          valid_count: body.valid_count,
          invalid_count: body.invalid_count,
          contracts: body.contracts as ContractSummary[]
        }
      }
    } catch (error) {
      return {
        ok: false,
        message: error instanceof Error ? error.message : 'Unknown error'
      }
    }
  })
  ipcMain.handle('backend:get-quality-reports', async () => {
    try {
      const response = await fetch('http://127.0.0.1:8000/quality-reports', {
        signal: AbortSignal.timeout(3000)
      })

      if (!response.ok) {
        return {
          ok: false,
          message: `Backend returned HTTP ${response.status}`
        }
      }

      const body: unknown = await response.json()

      if (
        typeof body !== 'object' ||
        body === null ||
        !('status' in body) ||
        (body.status !== 'available' && body.status !== 'not_generated') ||
        !('datasets' in body) ||
        !Array.isArray(body.datasets)
      ) {
        return {
          ok: false,
          message: 'Backend returned an invalid quality report.'
        }
      }

      const datasetsAreValid = body.datasets.every((dataset: unknown) => {
        if (typeof dataset !== 'object' || dataset === null) {
          return false
        }

        return (
          'dataset' in dataset &&
          typeof dataset.dataset === 'string' &&
          'contract_id' in dataset &&
          typeof dataset.contract_id === 'string' &&
          'contract_version' in dataset &&
          typeof dataset.contract_version === 'string' &&
          'records_examined' in dataset &&
          typeof dataset.records_examined === 'number' &&
          'records_accepted' in dataset &&
          typeof dataset.records_accepted === 'number' &&
          'records_rejected' in dataset &&
          typeof dataset.records_rejected === 'number' &&
          'acceptance_rate_percent' in dataset &&
          typeof dataset.acceptance_rate_percent === 'number' &&
          'rejection_rate_percent' in dataset &&
          typeof dataset.rejection_rate_percent === 'number' &&
          'parquet_exists' in dataset &&
          typeof dataset.parquet_exists === 'boolean'
        )
      })

      if (!datasetsAreValid) {
        return {
          ok: false,
          message: 'Backend returned invalid dataset information.'
        }
      }

      return {
        ok: true,
        data: {
          status: body.status,
          datasets: body.datasets as QualityDatasetReport[]
        }
      }
    } catch (error) {
      return {
        ok: false,
        message: error instanceof Error ? error.message : 'Unknown error'
      }
    }
  })
  ipcMain.handle('backend:get-paid-order-summary', async () => {
    try {
      const response = await fetch('http://127.0.0.1:8000/analytics/paid-order-summary', {
        signal: AbortSignal.timeout(3000)
      })

      if (!response.ok) {
        return {
          ok: false,
          message: `Backend returned HTTP ${response.status}`
        }
      }

      const body: unknown = await response.json()

      if (
        typeof body !== 'object' ||
        body === null ||
        !('query_name' in body) ||
        typeof body.query_name !== 'string' ||
        !('metric_definition' in body) ||
        typeof body.metric_definition !== 'string' ||
        !('rows' in body) ||
        !Array.isArray(body.rows) ||
        !('contracts_used' in body) ||
        !Array.isArray(body.contracts_used) ||
        !('policy_id' in body) ||
        typeof body.policy_id !== 'string' ||
        !('policy_version' in body) ||
        typeof body.policy_version !== 'string'
      ) {
        return {
          ok: false,
          message: 'Backend returned an invalid analytics response.'
        }
      }

      const rowsAreValid = body.rows.every((row: unknown) => {
        if (typeof row !== 'object' || row === null) {
          return false
        }

        return (
          'paid_revenue_dkk' in row &&
          typeof row.paid_revenue_dkk === 'string' &&
          'paid_order_count' in row &&
          typeof row.paid_order_count === 'number' &&
          'average_paid_order_value_dkk' in row &&
          typeof row.average_paid_order_value_dkk === 'string'
        )
      })

      const contractsAreValid = body.contracts_used.every((contract: unknown) => {
        if (typeof contract !== 'object' || contract === null) {
          return false
        }

        return (
          'dataset' in contract &&
          typeof contract.dataset === 'string' &&
          'contract_id' in contract &&
          typeof contract.contract_id === 'string' &&
          'contract_version' in contract &&
          typeof contract.contract_version === 'string'
        )
      })

      if (!rowsAreValid || !contractsAreValid) {
        return {
          ok: false,
          message: 'Backend returned invalid analytics data.'
        }
      }

      return {
        ok: true,
        data: body as PaidOrderSummaryData
      }
    } catch (error) {
      return {
        ok: false,
        message: error instanceof Error ? error.message : 'Unknown error'
      }
    }
  })
  ipcMain.handle('backend:agent-chat', async (_event, question: unknown) => {
    if (typeof question !== 'string' || question.trim().length === 0 || question.length > 4000) {
      return {
        ok: false,
        message: 'Question must contain between 1 and 4000 characters.'
      }
    }

    try {
      const response = await fetch('http://127.0.0.1:8000/agent/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          question: question.trim()
        }),
        signal: AbortSignal.timeout(120000)
      })

      if (!response.ok) {
        return {
          ok: false,
          message: `Backend returned HTTP ${response.status}`
        }
      }

      const body: unknown = await response.json()

      const isRecord = (value: unknown): value is Record<string, unknown> => {
        return typeof value === 'object' && value !== null && !Array.isArray(value)
      }

      if (!isRecord(body) || typeof body.answer !== 'string' || !Array.isArray(body.activity)) {
        return {
          ok: false,
          message: 'Backend returned an invalid agent response.'
        }
      }

      const allowedOutcomes: AgentActivityRecord['outcome'][] = [
        'pending',
        'success',
        'denied',
        'failed',
        'interrupted',
        'retried',
        'skipped'
      ]

      const activityIsValid = body.activity.every((record: unknown) => {
        if (!isRecord(record) || !isRecord(record.arguments)) {
          return false
        }

        const argumentsAreValid = Object.values(record.arguments).every(
          (argument) => typeof argument === 'string'
        )

        const resultIsValid = record.result === null || isRecord(record.result)

        return (
          typeof record.tool_name === 'string' &&
          argumentsAreValid &&
          allowedOutcomes.includes(record.outcome as AgentActivityRecord['outcome']) &&
          resultIsValid
        )
      })

      if (!activityIsValid) {
        return {
          ok: false,
          message: 'Backend returned invalid agent activity records.'
        }
      }

      return {
        ok: true,
        data: {
          answer: body.answer,
          activity: body.activity as AgentActivityRecord[]
        }
      }
    } catch (error) {
      return {
        ok: false,
        message: error instanceof Error ? error.message : 'Unknown error'
      }
    }
  })
  createWindow()

  app.on('activate', function () {
    // On macOS it's common to re-create a window in the app when the
    // dock icon is clicked and there are no other windows open.
    if (BrowserWindow.getAllWindows().length === 0) createWindow()
  })
})

// Quit when all windows are closed, except on macOS. There, it's common
// for applications and their menu bar to stay active until the user quits
// explicitly with Cmd + Q.
app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit()
  }
})

// In this file you can include the rest of your app's specific main process
// code. You can also put them in separate files and require them here.
