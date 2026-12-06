import { Component, type ErrorInfo, type ReactNode } from 'react'

interface Props {
  children: ReactNode
}

interface State {
  error: Error | null
}

/**
 * 页面级错误边界。
 *
 * React 里任何一个组件抛错，如果没有边界，整棵组件树会被卸载 —— 用户看到的是白屏。
 * 这里把它降级成一条可读的错误信息，导航栏仍然可用。
 */
export default class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('页面渲染出错:', error, info.componentStack)
  }

  render() {
    if (!this.state.error) return this.props.children

    return (
      <main id="main" className="page container">
        <header className="page__header">
          <h1 className="page__title">Something went wrong</h1>
        </header>
        <p className="prose">
          This page failed to render. You can <a href={import.meta.env.BASE_URL}>go back to the
          homepage</a> or open the CV PDF from the <a href={`${import.meta.env.BASE_URL}cv`}>CV page</a>.
        </p>
        <p className="state state--error">
          <code>{this.state.error.message}</code>
        </p>
      </main>
    )
  }
}
