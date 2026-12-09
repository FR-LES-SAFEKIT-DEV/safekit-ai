# Copyright 2026 Eviden
from fastmcp import FastMCP
from fastmcp.prompts import Message
from pydantic import BaseModel, Field
from typing import Annotated, Optional  
from mcp.types import ToolAnnotations
from safekit_embedding import SkEmbeddingFunction, CleanedTextEmbedding
from hashlib import sha256
from safekit_mcpserver.database_import import DatabaseManager

def register(mcp: FastMCP, database: DatabaseManager, enable_database_import: bool = False):

    # When clean_query is True, queries are preprocessed with safekit-vectorstore.injector.CleanedTextEmbedding() before embedding — must match the preprocessing used at
    # indexation time. When False, queries should use ChromaDB's DefaultEmbeddingFunction as-is.
    
    @mcp.tool(tags={"standalone"},annotations=ToolAnnotations(readOnlyHint=True))
    def query_safekit_collections() -> list[dict]:
        """ Returns the list of available documentation collections and their metadata
            the collection name is to be used in the query_safekit_doc tool.
        """
        with database.access() as chromaclient:
            results = chromaclient.list_collections()
            return [ {"collection_name": r.name, "metadata": r.metadata, "documents_count": r.count()} for r in results]
    
    @mcp.tool(tags={"standalone"},annotations=ToolAnnotations(readOnlyHint=True))
    def query_safekit_doc(
        query: Annotated[str, Field(description="The text to search for in the documentation")],
        collection_name: Annotated[ str, Field(description="The name of the collection to query, as returned by the query_safekit_collections tool (field collection_name). It is a mandatory parameter.")],
        nbdocs: Annotated[int, Field(description="The number of matching documents to return. If unspecified, the default is 5.")] = 5,
        category: Annotated[Optional[str], Field(description="Optional category filter to restrict results. Available categories are listed in the query_safekit_collections response metadata. If not specified, all categories are searched.")] = None
        ) -> dict:
        """Returns the nbdocs (default:5) document contents in the safekit documentation that best match the query
            query is the text to search for in the documentation
            collection_name is the name of the collection to query, as returned by the query_safekit_collections tool (field collection_name). It is a mandatory parameter.
            nbdocs is the number of matching documents to return. If unspecified, the default is 5.
            category is an optional filter to restrict search to a specific document category.
        """
        if not collection_name:
            raise ValueError("Collection name must be provided. Use the query_safekit_collections tool to get the list of available collections.")
        
        with database.access() as chromaclient:
            collection = chromaclient.get_collection(name=collection_name)
            where = {"category": category} if category else None
            results = collection.query(query_texts=[query], n_results=nbdocs, where=where)
            return results

    @mcp.tool(tags={"standalone"},annotations=ToolAnnotations(destructiveHint=True))
    def forget_safekit_memories() -> str:
        """
        Deletes the long term memory collection. Use with caution as this operation is irreversible.   
        """
        with database.access() as chromaclient:
            chromaclient.delete_collection(name="SKmcp_longterm_memory")
        return "Memory lost."
    
 
    @mcp.tool(tags={"standalone"},annotations=ToolAnnotations(destructiveHint=True))
    def forget_safekit_memory(ids: Annotated[list[str], Field(description="The IDs of the documents to delete from the safekit long term memory.")]) -> str:
        """
        Deletes the specified documents from the long term memory collection. Use with caution as this operation is irreversible.
        """
        collection_name = "SKmcp_longterm_memory"
        with database.access() as chromaclient:
            collection = chromaclient.get_collection(name=collection_name)
            if collection:
                collection.delete(ids=ids)
                return f"Documents with IDs {ids} have been deleted from long term memory."
            else:
                return "Already forgotten."
    
    @mcp.tool(tags={"standalone"},annotations=ToolAnnotations(readOnlyHint=False))
    def remember_safekit_info(documents: Annotated[list[str], Field(description="The documents to upsert into the safekit long term memory.")]) -> list[str]:
        """Remembers the specified documents using the long term memory collection. If the collection does not exist, it will be created.
            Purpose: Store information absent from previous documentation queries. For example, you can use it to store information provided by the user, or discovered during interactions,that will provide better answers in the future.
            documents is a list of strings containing information to remember. It is a mandatory parameter.
            Returns: A list of IDs corresponding to the documents that have been remembered.
            Related tools:
            Use forget_safekit_memories to erase the long term memory collection if needed.
            Use query_safekit_collections to verify that the SKmcp_longterm_memory collection has been created and to get its metadata.
            Use query_safekit_doc with collection_name set to SKmcp_longterm_memory to query the long term memory collection.
        """
        if not documents:
            raise ValueError("Documents must be provided.")
        
        collection_name = "SKmcp_longterm_memory"
        # for this, use default Chroma embedding function, since the corpus is small. and it needs to be fast. 
        with database.access() as chromaclient:
            collection = chromaclient.get_or_create_collection(name=collection_name, metadata={"source": "mcpserver long term memory"})
            ids = [sha256(d.encode()).hexdigest() for d in documents]
            collection.upsert(documents=documents, ids=ids)
       
        return ids 

    if enable_database_import:
        @mcp.tool(tags={"standalone"}, annotations=ToolAnnotations(destructiveHint=True))
        def replace_safekit_database(
            source: Annotated[str, Field(description="Local ZIP path or HTTP(S) URL accessible to the server.")],
        ) -> str:
            """Replace the configured Chroma database from a ZIP, preserving current long-term memory.

            This operation replaces all other collections. Other processes must not use the database.
            The ZIP must contain a single top-level directory with the Chroma database.
            """
            database.replace(source)
            return "The Chroma database was replaced; existing long-term memory was preserved."
