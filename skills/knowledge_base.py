"""知识库检索技能 - 基于 ChromaDB 向量检索"""
import os
import chromadb


class KnowledgeBaseSkill:
    """知识库检索技能：通过语义搜索从 FAQ 知识库中找到最相关的答案"""

    name = "search_knowledge"
    description = "从知识库中检索与用户问题相关的答案，适用于产品咨询、常见问题、使用指南等"

    # 相关度阈值：低于此值视为"未找到"
    RELEVANCE_THRESHOLD = 40

    def __init__(self, persist_dir: str = "./data/chromadb"):
        os.makedirs(persist_dir, exist_ok=True)
        self.client = chromadb.PersistentClient(path=persist_dir)
        self.collection = self.client.get_or_create_collection(
            name="knowledge_base",
            metadata={"hnsw:space": "cosine"}
        )
        self._init_default_data()

    def _init_default_data(self):
        """初始化默认知识库数据（仅首次）"""
        if self.collection.count() > 0:
            return

        default_faq = [
            {"q": "如何重置密码？",
             "a": '重置密码步骤：1. 点击登录页面的"忘记密码"；2. 输入注册邮箱；3. 查收重置邮件；4. 点击邮件中的链接设置新密码。如未收到邮件请检查垃圾箱或联系客服。'},
            {"q": "如何申请退款？",
             "a": '退款流程：1. 登录账户进入"我的订单"；2. 选择需要退款的订单；3. 点击"申请退款"并填写原因；4. 提交后1-3个工作日内审核，通过后3-7个工作日原路返回。'},
            {"q": "支持哪些支付方式？",
             "a": "支持：微信支付、支付宝、银联卡、信用卡（Visa/MasterCard）、Apple Pay。部分商品支持货到付款和分期付款。"},
            {"q": "如何查看订单物流？",
             "a": '查看物流：1. 登录后进入"我的订单"；2. 找到对应订单点击"查看物流"；3. 可看到实时物流信息，也可复制运单号到快递公司官网查询。'},
            {"q": "会员有什么权益？",
             "a": "会员权益：专属折扣（最高9折）、免费配送、优先客服、生日优惠券、积分翻倍、新品优先体验。分银卡/金卡/钻石卡三个等级。"},
            {"q": "如何联系人工客服？",
             "a": "联系方式：1. 在线客服 9:00-21:00；2. 电话 400-XXX-XXXX（工作时间）；3. 邮箱 support@example.com（24h内回复）；4. 微信公众号在线咨询。"},
            {"q": "商品质量问题怎么办？",
             "a": "质量问题处理：1. 收货7天内可退换货；2. 拍照保留问题商品；3. 订单页申请售后并提交照片；4. 审核通过后寄回（运费我们承担）；5. 收到后1-3天处理。"},
            {"q": "如何取消订单？",
             "a": '取消订单：1. 未发货可在"我的订单"直接取消；2. 已发货需先申请退货退款；3. 已签收按退货流程。定制/虚拟商品不支持取消，取消后1-3个工作日退款。'},
            {"q": "配送范围和时效？",
             "a": "配送说明：1. 大陆全覆盖（港澳台除外）；2. 一般1-3天发货、3-7天送达；3. 偏远地区额外1-3天；4. 部分城市支持次日达；5. 满99元免运费。"},
            {"q": "如何使用优惠券？",
             "a": '使用方法：1. 结算页点"使用优惠券"；2. 选择可用券或输入券码；3. 确认折扣后提交。每单限用一张，部分商品不参与，注意有效期。'},
        ]

        documents, metadatas, ids = [], [], []
        for i, faq in enumerate(default_faq):
            documents.append(f"{faq['q']} {faq['a']}")
            metadatas.append({"question": faq["q"], "answer": faq["a"]})
            ids.append(f"faq_{i}")

        self.collection.add(documents=documents, metadatas=metadatas, ids=ids)
        print(f"[知识库] 已初始化 {len(default_faq)} 条 FAQ")

    async def execute(self, query: str, top_k: int = 3) -> str:
        """
        执行知识库语义检索

        Returns:
            格式化的检索结果，或明确告知"未找到"
        """
        results = self.collection.query(query_texts=[query], n_results=top_k)

        if not results["metadatas"] or not results["metadatas"][0]:
            return "知识库中未找到相关信息。建议：1) 换个关键词再试；2) 创建工单由人工客服处理。"

        formatted = []
        best_relevance = 0

        for i, meta in enumerate(results["metadatas"][0]):
            distance = results["distances"][0][i] if results["distances"] else 1.0
            relevance = round((1 - distance) * 100, 1)
            if relevance > best_relevance:
                best_relevance = relevance
            formatted.append(
                f"[相关度 {relevance}%] {meta['question']}\n→ {meta['answer']}"
            )

        # 如果最佳相关度太低，明确告知没找到
        if best_relevance < self.RELEVANCE_THRESHOLD:
            return (
                f"知识库中未找到与「{query}」高度相关的信息（最高相关度仅 {best_relevance}%）。\n"
                f"建议创建工单由人工客服为您处理。\n\n"
                f"以下是不太相关的结果供参考：\n\n" + "\n\n".join(formatted)
            )

        return "以下是知识库中的相关信息：\n\n" + "\n\n".join(formatted)

    def add_knowledge(self, question: str, answer: str) -> str:
        """添加新知识到知识库"""
        doc_id = f"faq_{self.collection.count()}"
        self.collection.add(
            documents=[f"{question} {answer}"],
            metadatas=[{"question": question, "answer": answer}],
            ids=[doc_id],
        )
        return f"已添加：{question}"

    def get_stats(self) -> dict:
        return {"total_entries": self.collection.count(), "collection_name": self.collection.name}
