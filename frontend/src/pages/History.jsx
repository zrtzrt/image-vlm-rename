import React, { useState, useEffect } from 'react'
import { Card, Table, Tag, Typography, Statistic, Row, Col } from 'antd'
import { UploadOutlined, ThunderboltOutlined, DownloadOutlined } from '@ant-design/icons'
import { taskApi } from '../api'

function formatSize(bytes) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let i = 0
  let size = bytes
  while (size >= 1024 && i < units.length - 1) { size /= 1024; i++ }
  return `${size.toFixed(1)} ${units[i]}`
}

export default function History() {
  const [logs, setLogs] = useState([])
  const [usage, setUsage] = useState(null)
  const [pagination, setPagination] = useState({ page: 1, total: 0, perPage: 20 })

  useEffect(() => {
    loadLogs(1)
    loadUsage()
  }, [])

  const loadLogs = async (page = 1) => {
    try {
      const res = await taskApi.history(page, pagination.perPage)
      setLogs(res.data.logs)
      setPagination({ ...pagination, page, total: res.data.total })
    } catch {}
  }

  const loadUsage = async () => {
    try {
      const res = await taskApi.myUsage()
      setUsage(res.data.usage)
    } catch {}
  }

  const actionLabel = (action) => {
    const map = { upload: '上传', recognize: '识别', download: '下载' }
    return map[action] || action
  }

  const actionTag = (action) => {
    const map = { upload: 'blue', recognize: 'orange', download: 'green' }
    return <Tag color={map[action]}>{actionLabel(action)}</Tag>
  }

  const columns = [
    { title: '时间', dataIndex: 'created_at', key: 'time', width: 180, render: (v) => v ? new Date(v).toLocaleString('zh-CN') : '' },
    { title: '操作', dataIndex: 'action', key: 'action', width: 80, render: actionTag },
    { title: '任务ID', dataIndex: 'task_id', key: 'task_id', width: 80 },
    { title: '图片数', dataIndex: 'image_count', key: 'image_count', width: 80 },
    { title: '文件大小', key: 'file_size', width: 100, render: (_, r) => r.file_size_display || formatSize(r.file_size) },
    { title: '详情', dataIndex: 'detail', key: 'detail', ellipsis: true },
  ]

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      {usage && (
        <Card>
          <Row gutter={[16, 16]}>
            <Col xs={12} sm={8} md={4}>
              <Statistic title="任务总数" value={usage.total_tasks} prefix={<UploadOutlined />} />
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Statistic title="图片总数" value={usage.total_images} />
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Statistic title="识别次数" value={usage.total_recognitions} prefix={<ThunderboltOutlined />} />
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Statistic title="下载次数" value={usage.total_downloads} prefix={<DownloadOutlined />} />
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Statistic title="上传总量" value={formatSize(usage.total_upload_size)} />
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Statistic title="下载总量" value={formatSize(usage.total_download_size)} />
            </Col>
          </Row>
        </Card>
      )}

      <Card title="操作记录">
        <Table
          rowKey="id"
          columns={columns}
          dataSource={logs}
          scroll={{ x: 'max-content' }}
          pagination={{
            current: pagination.page,
            total: pagination.total,
            pageSize: pagination.perPage,
            onChange: (page) => loadLogs(page),
          }}
          size="small"
        />
      </Card>
    </div>
  )
}
