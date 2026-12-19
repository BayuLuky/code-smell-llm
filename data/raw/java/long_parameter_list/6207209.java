  public CommandEditor(
      CommandEditorView view,
      WorkspaceAgent workspaceAgent,
      IconRegistry iconRegistry,
      CommandManager commandManager,
      NamePage namePage,
      ProjectsPage projectsPage,
      CommandLinePage commandLinePage,
      GoalPage goalPage,
      PreviewUrlPage previewUrlPage,
      NotificationManager notificationManager,
      DialogFactory dialogFactory,
      EditorAgent editorAgent,
      CoreLocalizationConstant coreMessages,
      EditorMessages messages,
      NodeFactory nodeFactory,
      EventBus eventBus) {
    this.view = view;
    this.workspaceAgent = workspaceAgent;
    this.iconRegistry = iconRegistry;
    this.commandManager = commandManager;
    this.notificationManager = notificationManager;
    this.dialogFactory = dialogFactory;
    this.editorAgent = editorAgent;
    this.coreMessages = coreMessages;
    this.messages = messages;
    this.nodeFactory = nodeFactory;
    this.eventBus = eventBus;

    view.setDelegate(this);

    pages = new LinkedList<>();
    pages.add(previewUrlPage);
    pages.add(projectsPage);
    pages.add(goalPage);
    pages.add(commandLinePage);
    pages.add(namePage);
  }
