import React, { useState, useEffect, useRef, useCallback } from 'react'
import { Upload, Button, Card, Table, Input, Tag, Space, message, Modal, Progress, Typography, Image, Popconfirm, Alert } from 'antd'
import { InboxOutlined, DownloadOutlined, DeleteOutlined, SettingOutlined, EyeOutlined, ReloadOutlined } from '@ant-design/icons'
import { taskApi, settingsApi } from '../api'

const { Dragger } = Upload

const DEFAULT_FORMAT = '{发货日期}-{客户名称}-{条码编号}-{总计}'

const isMobile = () => window.innerWidth < 768

export default function Dashboard() {
  const [fileList, setFileList] = useState([])
  const [formatTemplate, setFormatTemplate] = useState(DEFAULT_FORMAT)
  const [tasks, setTasks] = useState([])
  const [loading, setLoading] = useState(false)
  const [detailTask, setDetailTask] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [pagination, setPagination] = useState({ page: 1, total: 0, perPage: 10 })
  const [formatModalOpen, setFormatModalOpen] = useState(false)
  const pollingRef = useRef(null)

  useEffect(() => {
    loadFormat()
    loadTasks(1)
    return () => stopPolling()
  }, [])

  const startPolling = useCallback(() => {
    stopPolling()
    pollingRef.current = setInterval(() => {
      loadTasks(pagination.page)
    }, 2000)
  }, [pagination.page])

  const stopPolling = useCallback(() => {
    if (pollingRef.current) {
      clearInterval(pollingRef.current)
      pollingRef.current = null
    }
  }, [])

  // Auto-poll when any task is processing
  useEffect(() => {
    const hasProcessing = tasks.some(t => t.status === 'processing' || t.status === 'pending')
    if (hasProcessing) {
      startPolling()
    } else {
      stopPolling()
    }
  }, [tasks])

  const loadFormat = async () => {
    try {
      const res = await settingsApi.getFormat()
      setFormatTemplate(res.data.format_template || DEFAULT_FORMAT)
    } catch {}
  }

  const loadTasks = async (page) => {
    try {
      const res = await taskApi.list(page, pagination.perPage)
      setTasks(res.data.tasks)
      setPagination(prev => ({ ...prev, page, total: res.data.total }))
    } catch {}
  }

  const handleUpload = async () => {
    if (!fileList.length) {
      message.warning('请先选择图片')
      return
    }

    setLoading(true)
    try {
      const formData = new FormData()
      fileList.forEach((f) => formData.append('images', f))
      formData.append('format_template', formatTemplate)

      const res = await taskApi.create(formData)
      message.success(`已创建任务 #${res.data.task.id}，包含 ${res.data.task.images?.length || 0} 张图片，正在自动识别...`)
      setFileList([])
      loadTasks(1)
      startPolling()
    } catch (err) {
      message.error(err.response?.data?.msg || '上传失败')
    } finally {
      setLoading(false)
    }
  }

  const handleDownload = async (taskId) => {
    try {
      const res = await taskApi.download(taskId)
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const link = document.createElement('a')
      link.href = url
      link.download = `task_${taskId}.zip`
      link.click()
      window.URL.revokeObjectURL(url)
    } catch (err) {
      message.error('下载失败')
    }
  }

  const handleDelete = async (taskId) => {
    try {
      await taskApi.delete(taskId)
      message.success('已删除')
      loadTasks(pagination.page)
      if (detailTask?.id === taskId) setDetailTask(null)
    } catch (err) {
      message.error('删除失败')
    }
  }

  const openDetail = async (taskId) => {
    setDetailLoading(true)
    setDetailTask(null)
    try {
      const res = await taskApi.get(taskId)
      setDetailTask(res.data.task)
    } catch (err) {
      message.error('获取详情失败')
    } finally {
      setDetailLoading(false)
    }
  }

  const refreshDetail = async () => {
    if (!detailTask) return
    try {
      const res = await taskApi.get(detailTask.id)
      setDetailTask(res.data.task)
    } catch {}
  }

  const handleFieldEdit = async (taskId, imageId, field, value) => {
    try {
      const img = detailTask.images.find((i) => i.id === imageId)
      const updatedResponse = { ...(img.llm_response || {}), [field]: value }
      const res = await taskApi.updateImage(taskId, imageId, { llm_response: updatedResponse })
      setDetailTask({
        ...detailTask,
        images: detailTask.images.map((i) => (i.id === imageId ? res.data.image : i)),
      })
      message.success('已更新')
    } catch (err) {
      message.error('更新失败')
    }
  }

  const statusRender = (status, progress) => {
    const label = { pending: '待识别', processing: '识别中', done: '已完成', failed: '失败' }
    const color = { pending: 'default', processing: 'processing', done: 'success', failed: 'error' }
    if (status === 'processing' && progress) {
      const [done, total] = progress.split('/').map(Number)
      const percent = total > 0 ? Math.round((done / total) * 100) : 0
      return (
        <Space direction="vertical" size={0} style={{ width: '100%' }}>
          <Tag color={color[status]}>{label[status]}</Tag>
          <Progress percent={percent} size="small" format={() => progress} />
        </Space>
      )
    }
    if (status === 'failed') {
      return <Tag color="error">失败</Tag>
    }
    return <Tag color={color[status]}>{label[status] || status}</Tag>
  }

  const taskColumns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '状态', key: 'status', width: 120, render: (_, r) => statusRender(r.status, r.progress) },
    { title: '图片数', dataIndex: 'image_count', key: 'image_count', width: 70, align: 'center' },
    ...(isMobile() ? [] : [
      { title: '命名格式', dataIndex: 'format_template', key: 'format', ellipsis: true },
    ]),
    { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: isMobile() ? 120 : 170, render: (v) => v ? new Date(v).toLocaleString('zh-CN', isMobile() ? { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' } : undefined) : '' },
  ]

  const getImageColumns = () => {
    if (!detailTask?.images?.length) return []
    const firstResponse = detailTask.images[0]?.llm_response || {}
    const fields = Object.keys(firstResponse)

    return [
      {
        title: '预览', key: 'preview', width: 80,
        render: (_, record) => (
          <Image
            src={taskApi.imageUrl(record.file_path)}
            width={50}
            height={50}
            style={{ objectFit: 'cover', borderRadius: 4 }}
            fallback="data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNTAiIGhlaWdodD0iNTAiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+PHJlY3Qgd2lkdGg9IjUwIiBoZWlnaHQ9IjUwIiBmaWxsPSIjZWVlIi8+PC9zdmc+"
          />
        ),
      },
      { title: '原文件名', dataIndex: 'original_name', key: 'original', width: 140, ellipsis: true },
      { title: '新文件名', dataIndex: 'new_name', key: 'new', width: 200, ellipsis: true },
      {
        title: '错误', dataIndex: 'error', key: 'error', width: 160, ellipsis: true,
        render: (v) => v ? <Typography.Text type="danger" title={v}>{v}</Typography.Text> : '-',
      },
      ...fields.map((field) => ({
        title: field,
        key: field,
        width: 120,
        render: (_, record) => {
          if (detailTask.status !== 'done') return record.llm_response?.[field] || '-'
          return (
            <Input
              size="small"
              value={record.llm_response?.[field] || ''}
              onBlur={(e) => e.target.value !== (record.llm_response?.[field] || '') && handleFieldEdit(detailTask.id, record.id, field, e.target.value)}
              onPressEnter={(e) => handleFieldEdit(detailTask.id, record.id, field, e.target.value)}
            />
          )
        },
      })),
    ]
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      {/* Upload Area */}
      <Card title="上传图片">
        <div style={{ display: 'flex', flexDirection: isMobile() ? 'column' : 'row', justifyContent: 'space-between', alignItems: isMobile() ? 'flex-start' : 'center', marginBottom: 16, gap: isMobile() ? 8 : 0 }}>
          <Typography.Text style={{ fontSize: isMobile() ? 13 : 14 }}>命名格式: <Typography.Text code>{formatTemplate}</Typography.Text></Typography.Text>
          <Button icon={<SettingOutlined />} onClick={() => setFormatModalOpen(true)} size={isMobile() ? 'small' : 'middle'}>设置格式</Button>
        </div>
        <Dragger
          multiple
          accept="image/*"
          fileList={fileList}
          beforeUpload={(file) => {
            setFileList((prev) => [...prev, file])
            return false
          }}
          onRemove={(file) => {
            setFileList((prev) => prev.filter((f) => f !== file))
          }}
        >
          <p><InboxOutlined style={{ fontSize: isMobile() ? 32 : 48, color: '#1890ff' }} /></p>
          <p style={{ fontSize: isMobile() ? 13 : 14 }}>点击或拖拽图片到此处上传</p>
          <p style={{ color: '#999', fontSize: isMobile() ? 12 : 14 }}>上传后自动识别，支持 PNG、JPG、JPEG、GIF、BMP、WEBP</p>
        </Dragger>
        <div style={{ marginTop: 16, textAlign: 'right' }}>
          <Button type="primary" onClick={handleUpload} loading={loading} disabled={!fileList.length}>
            上传并识别 ({fileList.length} 张)
          </Button>
        </div>
      </Card>

      {/* Task List - click row to open detail */}
      <Card title="任务列表">
        <Table
          rowKey="id"
          columns={taskColumns}
          dataSource={tasks}
          scroll={{ x: 'max-content' }}
          onRow={(record) => ({
            onClick: () => openDetail(record.id),
            style: { cursor: 'pointer' },
          })}
          pagination={{
            current: pagination.page,
            total: pagination.total,
            pageSize: pagination.perPage,
            onChange: (page) => loadTasks(page),
          }}
          size="small"
        />
      </Card>

      {/* Detail Modal */}
      <Modal
        title={
          <Space>
            <span>任务 #{detailTask?.id} 识别结果</span>
            {detailTask?.status === 'processing' && <Tag color="processing">识别中 {detailTask.progress}</Tag>}
          </Space>
        }
        open={!!detailTask}
        onCancel={() => setDetailTask(null)}
        width={isMobile() ? '100%' : 1100}
        style={isMobile() ? { top: 0, maxWidth: '100vw', padding: 0 } : undefined}
        styles={isMobile() ? { body: { padding: '12px' } } : undefined}
        footer={detailTask ? [
          <Button key="refresh" icon={<ReloadOutlined />} onClick={refreshDetail}>刷新</Button>,
          detailTask.status === 'failed' && (
            <Button key="retry" type="primary" onClick={() => {
              taskApi.recognize(detailTask.id).then(() => {
                message.success('已重新开始识别')
                refreshDetail()
              }).catch(() => message.error('操作失败'))
            }}>重新识别</Button>
          ),
          (detailTask.status === 'done' || detailTask.status === 'failed') && (
            <Button key="download" icon={<DownloadOutlined />} onClick={() => handleDownload(detailTask.id)}>下载ZIP</Button>
          ),
          <Popconfirm key="delete" title="确认删除此任务？" onConfirm={() => { handleDelete(detailTask.id); setDetailTask(null) }}>
            <Button danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>,
          <Button key="close" onClick={() => setDetailTask(null)}>关闭</Button>,
        ].filter(Boolean) : []}
        loading={detailLoading}
      >
        {detailTask && (
          <>
            {detailTask.status === 'failed' && detailTask.error && (
              <Alert
                message="识别失败"
                description={detailTask.error}
                type="error"
                showIcon
                style={{ marginBottom: 16 }}
                action={
                  <Button size="small" onClick={() => {
                    taskApi.recognize(detailTask.id).then(() => {
                      message.success('已重新开始识别')
                      refreshDetail()
                    }).catch(() => message.error('操作失败'))
                  }}>
                    重试
                  </Button>
                }
              />
            )}
            {detailTask.images?.some(img => img.error) && detailTask.status !== 'failed' && (
              <Alert
                message="部分图片识别失败"
                description={detailTask.images.filter(img => img.error).map(img => `${img.original_name}: ${img.error}`).join('; ')}
                type="warning"
                showIcon
                style={{ marginBottom: 16 }}
              />
            )}
            <Table
              rowKey="id"
              size="small"
              scroll={{ x: 'max-content' }}
              columns={getImageColumns()}
              dataSource={detailTask.images}
              pagination={detailTask.images.length > 10 ? { pageSize: 10 } : false}
            />
          </>
        )}
      </Modal>

      {/* Format Settings Modal */}
      <Modal
        title="设置命名格式"
        open={formatModalOpen}
        onOk={async () => {
          try {
            await settingsApi.setFormat(formatTemplate)
            message.success('格式已保存')
            setFormatModalOpen(false)
          } catch (err) {
            message.error('保存失败')
          }
        }}
        onCancel={() => setFormatModalOpen(false)}
      >
        <div style={{ marginBottom: 12 }}>
          <Typography.Text type="secondary">
            括号内为提取说明，传给AI理解：{'{条码编号（前面部分）}'} {'{客户名称（简称）}'}
          </Typography.Text>
          <br />
          <Typography.Text type="secondary">
            修饰符：{'{字段|before:X}'} 取X前，{'{字段|after:X}'} 取X后，{'{字段|nosymbols}'} 去掉符号
          </Typography.Text>
        </div>
        <Input
          value={formatTemplate}
          onChange={(e) => setFormatTemplate(e.target.value)}
          placeholder={DEFAULT_FORMAT}
        />
      </Modal>
    </div>
  )
}
