import React, { useState, useEffect } from 'react'
import { Card, Table, Tag, Button, Modal, Row, Col, Statistic, message, Typography, Form, Input, Select, Popconfirm } from 'antd'
import { UserOutlined, DeleteOutlined, TeamOutlined, BarChartOutlined, PlusOutlined, KeyOutlined } from '@ant-design/icons'
import { adminApi } from '../api'

function formatSize(bytes) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let i = 0
  let size = bytes
  while (size >= 1024 && i < units.length - 1) { size /= 1024; i++ }
  return `${size.toFixed(1)} ${units[i]}`
}

export default function Admin() {
  const [users, setUsers] = useState([])
  const [globalUsage, setGlobalUsage] = useState(null)
  const [logs, setLogs] = useState([])
  const [logPagination, setLogPagination] = useState({ page: 1, total: 0, perPage: 20 })
  const [addUserModalOpen, setAddUserModalOpen] = useState(false)
  const [addUserForm] = Form.useForm()
  const [addUserLoading, setAddUserLoading] = useState(false)
  const [resetPwdModalOpen, setResetPwdModalOpen] = useState(false)
  const [resetPwdUser, setResetPwdUser] = useState(null)
  const [resetPwdForm] = Form.useForm()
  const [resetPwdLoading, setResetPwdLoading] = useState(false)

  useEffect(() => {
    loadUsers()
    loadGlobalUsage()
    loadLogs(1)
  }, [])

  const loadUsers = async () => {
    try {
      const res = await adminApi.listUsers()
      setUsers(res.data.users)
    } catch {}
  }

  const loadGlobalUsage = async () => {
    try {
      const res = await adminApi.globalUsage()
      setGlobalUsage(res.data)
    } catch {}
  }

  const loadLogs = async (page = 1) => {
    try {
      const res = await adminApi.allLogs(page, logPagination.perPage)
      setLogs(res.data.logs)
      setLogPagination({ ...logPagination, page, total: res.data.total })
    } catch {}
  }

  const handleAddUser = async (values) => {
    setAddUserLoading(true)
    try {
      await adminApi.createUser(values)
      message.success('用户已添加')
      setAddUserModalOpen(false)
      addUserForm.resetFields()
      loadUsers()
    } catch (err) {
      message.error(err.response?.data?.msg || '添加失败')
    } finally {
      setAddUserLoading(false)
    }
  }

  const handleRoleChange = async (userId, currentRole) => {
    const newRole = currentRole === 'admin' ? 'user' : 'admin'
    Modal.confirm({
      title: '确认修改角色',
      content: `将用户角色从 ${currentRole === 'admin' ? '管理员' : '用户'} 改为 ${newRole === 'admin' ? '管理员' : '用户'}？`,
      onOk: async () => {
        try {
          await adminApi.updateUserRole(userId, newRole)
          message.success('角色已更新')
          loadUsers()
        } catch (err) {
          message.error('更新失败')
        }
      },
    })
  }

  const handleResetPassword = async (values) => {
    setResetPwdLoading(true)
    try {
      await adminApi.resetUserPassword(resetPwdUser.id, values.new_password)
      message.success('密码已重置')
      setResetPwdModalOpen(false)
      resetPwdForm.resetFields()
      setResetPwdUser(null)
    } catch (err) {
      message.error(err.response?.data?.msg || '重置失败')
    } finally {
      setResetPwdLoading(false)
    }
  }

  const handleDeleteUser = async (userId, username) => {
    Modal.confirm({
      title: '确认删除用户',
      content: `确定要删除用户 "${username}" 吗？`,
      onOk: async () => {
        try {
          await adminApi.deleteUser(userId)
          message.success('用户已删除')
          loadUsers()
        } catch (err) {
          message.error(err.response?.data?.msg || '删除失败')
        }
      },
    })
  }

  const userColumns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '用户名', dataIndex: 'username', key: 'username' },
    {
      title: '角色', dataIndex: 'role', key: 'role', width: 100,
      render: (role) => <Tag color={role === 'admin' ? 'red' : 'blue'}>{role === 'admin' ? '管理员' : '用户'}</Tag>,
    },
    {
      title: '使用量', key: 'usage', width: 400,
      render: (_, record) => record.usage ? (
        <Typography.Text type="secondary">
          任务{record.usage.total_tasks || 0} / 图片{record.usage.total_images || 0} / 上传{formatSize(record.usage.total_upload_size)} / 下载{formatSize(record.usage.total_download_size)}
        </Typography.Text>
      ) : '-',
    },
    {
      title: '操作', key: 'actions', width: 250,
      render: (_, record) => (
        <>
          <Button size="small" onClick={() => handleRoleChange(record.id, record.role)} style={{ marginRight: 8 }}>
            {record.role === 'admin' ? '设为用户' : '设为管理员'}
          </Button>
          <Button size="small" icon={<KeyOutlined />} onClick={() => { setResetPwdUser(record); setResetPwdModalOpen(true) }} style={{ marginRight: 8 }}>
            重置密码
          </Button>
          <Popconfirm title={`删除用户 "${record.username}"？`} onConfirm={() => handleDeleteUser(record.id, record.username)}>
            <Button size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </>
      ),
    },
  ]

  const logColumns = [
    { title: '时间', dataIndex: 'created_at', key: 'time', width: 180, render: (v) => v ? new Date(v).toLocaleString('zh-CN') : '' },
    { title: '用户ID', dataIndex: 'user_id', key: 'user_id', width: 70 },
    { title: '操作', dataIndex: 'action', key: 'action', width: 80 },
    { title: '任务ID', dataIndex: 'task_id', key: 'task_id', width: 70 },
    { title: '图片数', dataIndex: 'image_count', key: 'image_count', width: 70 },
    { title: '大小', key: 'file_size', width: 100, render: (_, r) => r.file_size_display || formatSize(r.file_size) },
    { title: '详情', dataIndex: 'detail', key: 'detail', ellipsis: true },
  ]

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      {globalUsage?.summary && (
        <Card>
          <Row gutter={[16, 16]}>
            <Col xs={12} sm={8} md={4}><Statistic title="用户总数" value={globalUsage.summary.total_users} prefix={<TeamOutlined />} /></Col>
            <Col xs={12} sm={8} md={4}><Statistic title="任务总数" value={globalUsage.summary.total_tasks} /></Col>
            <Col xs={12} sm={8} md={4}><Statistic title="图片总数" value={globalUsage.summary.total_images} /></Col>
            <Col xs={12} sm={8} md={4}><Statistic title="识别总次数" value={globalUsage.summary.total_recognitions} prefix={<BarChartOutlined />} /></Col>
            <Col xs={12} sm={8} md={4}><Statistic title="上传总量" value={formatSize(globalUsage.summary.total_upload_size)} /></Col>
            <Col xs={12} sm={8} md={4}><Statistic title="下载总量" value={formatSize(globalUsage.summary.total_download_size)} /></Col>
          </Row>
        </Card>
      )}

      <Card
        title="用户管理"
        extra={<Button type="primary" icon={<PlusOutlined />} onClick={() => setAddUserModalOpen(true)}>添加用户</Button>}
      >
        <Table rowKey="id" columns={userColumns} dataSource={users} size="small" pagination={false} scroll={{ x: 'max-content' }} />
      </Card>

      <Card title="全局操作日志">
        <Table
          rowKey="id"
          columns={logColumns}
          dataSource={logs}
          size="small"
          scroll={{ x: 'max-content' }}
          pagination={{
            current: logPagination.page,
            total: logPagination.total,
            pageSize: logPagination.perPage,
            onChange: (page) => loadLogs(page),
          }}
        />
      </Card>

      {/* Add User Modal */}
      <Modal
        title="添加用户"
        open={addUserModalOpen}
        onCancel={() => { setAddUserModalOpen(false); addUserForm.resetFields() }}
        onOk={() => addUserForm.submit()}
        confirmLoading={addUserLoading}
      >
        <Form form={addUserForm} onFinish={handleAddUser} layout="vertical">
          <Form.Item name="username" label="用户名" rules={[
            { required: true, message: '请输入用户名' },
            { min: 3, message: '至少3个字符' },
          ]}>
            <Input prefix={<UserOutlined />} />
          </Form.Item>
          <Form.Item name="password" label="密码" rules={[
            { required: true, message: '请输入密码' },
            { min: 6, message: '至少6个字符' },
          ]}>
            <Input.Password />
          </Form.Item>
          <Form.Item name="role" label="角色" initialValue="user">
            <Select options={[
              { value: 'user', label: '普通用户' },
              { value: 'admin', label: '管理员' },
            ]} />
          </Form.Item>
        </Form>
      </Modal>

      {/* Reset Password Modal */}
      <Modal
        title={`重置密码 - ${resetPwdUser?.username || ''}`}
        open={resetPwdModalOpen}
        onCancel={() => { setResetPwdModalOpen(false); resetPwdForm.resetFields(); setResetPwdUser(null) }}
        onOk={() => resetPwdForm.submit()}
        confirmLoading={resetPwdLoading}
      >
        <Form form={resetPwdForm} onFinish={handleResetPassword} layout="vertical">
          <Form.Item name="new_password" label="新密码" rules={[
            { required: true, message: '请输入新密码' },
            { min: 6, message: '至少6个字符' },
          ]}>
            <Input.Password />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
