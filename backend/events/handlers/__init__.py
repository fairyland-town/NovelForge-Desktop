"""backend.events.handlers — 事件处理器。

包含：
- state_extraction_handler: ChapterSaved → MetadataExtracted
- character_handler: MetadataExtracted → CharacterRegistry + RelationshipRegistry
- foreshadow_handler: MetadataExtracted → Foreshadowing
- story_handler: MetadataExtracted → StoryRegistry
"""
